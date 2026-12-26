"""Conversation decisions and durable publication shared by web and grading routes."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from . import operations, policy, tms
from .config import digest, reveal, seal
from .db import Case, Contact, Entry, Operation, audit, now, transaction
from .language import LANGS, OPENERS, detect, interpret, say, summary


def messages(s, c, after=0):
    rows = s.scalars(
        select(Entry)
        .where(Entry.tenant == c.tenant, Entry.case_id == c.id, Entry.seq > after, Entry.role != "system")
        .order_by(Entry.seq)
    )
    return [{"seq": e.seq, "role": e.role, "text": reveal(e.body), "at": e.created} for e in rows]


def publish(s, c, text, ref=None, role="bot"):
    if c.state == "stopped" or s.get(Contact, c.contact, with_for_update=True).suppressed:
        return []
    if c.owner and role == "bot":
        return []
    audit(s, c, "message", text, role, ref)
    return [text]


def intake(tenant, row, snapshot=None, auto=True):
    try:
        awb = row["awb"]
        tms.check_awb(awb)
        reason = row["reason_code"]
        ndr = row["ndr_id"]
        attempted = datetime.fromisoformat(row["attempted_at"])
        customer = row["customer"]
        lang = customer.get("preferred_language")
        brand = row["brand"]
        city = (row.get("address") or {}).get("city", "")
        if (
            not isinstance(brand, str)
            or not brand.strip()
            or not isinstance(city, str)
            or not isinstance(ndr, str)
            or not ndr
            or not attempted.tzinfo
            or reason not in OPENERS
        ):
            raise ValueError()
    except (TypeError, KeyError, ValueError, AttributeError):
        raise tms.Problem("INVALID_NDR") from None
    ndr_ref = digest(tenant, ndr)
    awb_ref = digest(tenant, awb)
    phone_ref = digest(tenant, customer.get("phone") or awb)
    with transaction() as s:
        s.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(ndr_ref, 0))))
        c = s.scalar(select(Case).filter_by(tenant=tenant, ndr_ref=ndr_ref).with_for_update())
        if c and c.awb_ref != awb_ref:
            raise tms.Problem("NDR_MISMATCH", 409)
        s.execute(insert(Contact).values(tenant=tenant, phone_ref=phone_ref).on_conflict_do_nothing())
        person = s.scalar(select(Contact).filter_by(tenant=tenant, phone_ref=phone_ref).with_for_update())
        if snapshot and snapshot["opted_out"]:
            person.suppressed = person.suppressed or now()
        if c:
            if c.contact != person.id:
                raise tms.Problem("IDENTITY_CHANGED", 409)
            if person.suppressed or c.owner or c.state not in ("collect", "confirm"):
                return c.id, []
            if snapshot and (
                not operations.eligible(snapshot, "reattempt")
                or snapshot.get("payment_mode") == "PREPAID_PENDING"
                or any(e.get("event") == "ADDRESS_UPDATED" for e in snapshot["timeline"])
            ):
                c.state = "closed"
                c.draft = None
                audit(s, c, "externally_changed")
                return c.id, []
            return c.id, [m["text"] for m in messages(s, c) if m["role"] == "bot"][-1:]
        active = row.get("status", "open") == "open" and (
            not snapshot or operations.eligible(snapshot, "reattempt")
        )
        state = "stopped" if person.suppressed else ("collect" if active else "closed")
        if snapshot and (
            snapshot.get("payment_mode") == "PREPAID_PENDING"
            or any(e.get("event") == "ADDRESS_UPDATED" for e in snapshot["timeline"])
        ):
            state = "closed" if state != "stopped" else state
        c = Case(
            tenant=tenant,
            contact=person.id,
            awb_ref=awb_ref,
            ndr_ref=ndr_ref,
            suffix=awb[-4:],
            reason=reason,
            brand=brand,
            attempted=attempted,
            language=lang if lang in LANGS else "en",
            state=state,
            context=seal({"awb": awb, "city": city}),
        )
        s.add(c)
        s.flush()
        audit(s, c, "ndr_received", reason)
        return c.id, open_chat(s, c) if auto else []


def open_chat(s, c):
    if c.state != "collect" or c.posted:
        return []
    result = publish(s, c, say(c.language, OPENERS[c.reason]), "open")
    if result:
        c.posted = now()
    return result


def start(tenant, awb):
    return intake(tenant, tms.ndr(tenant, awb), tms.shipment(tenant, awb))


def propose(c, intent, fields, pin_ok):
    """Merge incomplete customer input without carrying consent across revisions."""
    old = reveal(c.draft) if c.draft else {}
    if intent == "yes" and c.reason == "COD_NOT_READY" and not old:
        intent = "payment-mode"
    if intent == "no":
        c.draft = None
        c.state = "collect"
        c.revision += 1
        return say(c.language, "unclear")
    if intent not in ("reattempt", "address", "payment-mode", "rto"):
        if intent in ("no_promise", "redirect", "unclear"):
            c.draft = None
            c.state = "collect"
        return say(c.language, "no_promise" if intent == "no_promise" else "unclear")
    target = old.get("payload", {}) if old.get("action") == intent else {}
    target.update(fields)
    warning = None
    if intent == "reattempt":
        target["note"] = "Customer confirmed in chat"
        if "date" not in target:
            warning = "date"
        elif target.get("slot") not in policy.SLOTS:
            warning = "slot"
        elif not policy.valid_target(intent, target):
            warning = "invalid"
            target.pop("date", None)
    elif intent == "address":
        target["city"] = reveal(c.context)["city"]
        if ("pincode" in fields and not pin_ok) or not target.get("pincode"):
            target.pop("pincode", None)
            warning = "pin"
        elif not policy.valid_target(intent, target):
            warning = "address"
    elif intent == "payment-mode":
        target = {"mode": "prepaid"}
    else:
        target = {"reason": "Customer confirmed return"}
    c.revision += 1
    c.draft = seal({"action": intent, "payload": target})
    c.state = "collect" if warning else "confirm"
    return (
        say(c.language, warning)
        if warning
        else say(c.language, "confirm", summary(c.language, intent, target))
    )


def turn(tenant, cid, text, *, version=None, revision=None, request_id=None, selection=None):
    text = text.strip()
    if not text or len(text) > 1500:
        raise tms.Problem("INVALID_TEXT", 422)
    intent, fields = interpret(text) if not selection else ("reattempt", selection)
    pin_ok = tms.serviceable(tenant, fields["pincode"]) if fields.get("pincode") else False
    op_id = None
    ref = f"request:{request_id}" if request_id else None
    with transaction() as s:
        c = s.scalar(select(Case).filter_by(tenant=tenant, id=cid).with_for_update())
        if not c:
            raise tms.Problem("UNKNOWN_CASE", 404)
        person = s.get(Contact, c.contact, with_for_update=True)
        if ref:
            prior = s.scalar(select(Entry).filter_by(case_id=c.id, ref=ref))
            if prior:
                if reveal(prior.body) != text:
                    raise tms.Problem("REQUEST_ID_REUSED", 409)
                return []
        if person.suppressed or c.state == "stopped":
            return []
        if intent != "stop":
            if version is not None and version != c.version:
                raise tms.Problem("STALE_VIEW", 409)
            if revision is not None and revision != c.revision:
                raise tms.Problem("STALE_PROPOSAL", 409)
        if not c.manual and not selection:
            c.language = detect(text, c.language)
        c.replied = c.replied or now()
        audit(s, c, "customer_turn", text, "customer", ref)
        if intent == "stop":
            person.suppressed = now()
            c.state = "stopped"
            c.owner = None
            c.draft = None
            audit(s, c, "suppressed")
            op_id = operations.queue(s, c, "opt-out", {})
        elif c.owner:
            return []
        elif c.state == "writing":
            op_id = s.scalar(select(Operation.id).filter_by(case_id=cid, revision=c.revision))
        elif intent == "help" and c.state not in ("review", "waiting", "resolved"):
            c.state = "waiting"
            c.draft = None
            c.escalated = now()
            audit(s, c, "human_requested")
            return publish(s, c, say(c.language, "help"))
        elif c.state in ("closed", "resolved"):
            return publish(s, c, say(c.language, "done"))
        elif c.state in ("waiting", "review"):
            return []
        elif intent == "close_politely":
            c.state = "closed"
            c.draft = None
            audit(s, c, "polite_close")
            return publish(s, c, say(c.language, intent))
        elif intent == "yes" and c.state == "confirm":
            proposed = reveal(c.draft)
            if not policy.valid_target(proposed["action"], proposed["payload"]):
                c.state = "collect"
                c.draft = None
                return publish(s, c, say(c.language, "invalid"))
            c.state = "writing"
            op_id = operations.queue(s, c, proposed["action"], proposed["payload"])
        else:
            reply = propose(c, intent, fields, pin_ok)
            audit(s, c, "proposal" if c.state == "confirm" else "clarification", intent)
            return publish(s, c, reply)
    if not op_id:
        raise tms.Problem("OPERATION_NOT_FOUND", 409)
    status = operations.execute(op_id)
    if status == "EXECUTING":
        raise tms.Problem("IN_PROGRESS", 409)
    with transaction() as s:
        c = s.get(Case, cid, with_for_update=True)
        op = s.get(Operation, op_id)
        receipt = "review:" + op.id
        previous = s.scalar(select(Entry).filter_by(case_id=c.id, ref=receipt))
        if op.action == "opt-out":
            # One inline acknowledgement of local suppression, never an outbound follow-up.
            return [say(c.language, "stop")]
        if status == "SUCCEEDED":
            verified = s.scalar(select(Entry).filter_by(case_id=c.id, ref="verified:" + op.id))
            if c.owner or s.get(Contact, c.contact, with_for_update=True).suppressed:
                return []
            return [reveal(verified.body)] if verified else []
        if not previous:
            publish(s, c, say(c.language, "review"), receipt)
    raise tms.Problem("NEEDS_REVIEW")

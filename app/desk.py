"""Background intake and desk operations. No TMS requests from dashboard refreshes."""

import logging
from datetime import timedelta
from statistics import median

from sqlalchemy import case, or_, select

from . import dialogue, operations, tms
from .config import digest, reveal, settings
from .db import Attempt, Case, Contact, Entry, Grant, Operation, Tenant, audit, now, transaction
from .language import say

SAFE_REPLIES = (
    "help",
    "date",
    "address",
    "slot",
    "pin",
    "no_promise",
    "unclear",
    "refused",
    "cash",
    "review",
)


def demo():
    key = settings.tms_api_key.get_secret_value()
    if not key:
        raise tms.Problem("DEMO_UNAVAILABLE")
    return tms.tenant_for(key, "demo")


def tick_case(s, c, stamp):
    person = s.get(Contact, c.contact, with_for_update=True)
    if c.owner or c.replied or c.state != "collect" or person.suppressed:
        return
    if not c.posted:
        dialogue.open_chat(s, c)
    elif not c.reminded and stamp >= c.posted + timedelta(minutes=settings.reminder_minutes):
        dialogue.publish(s, c, say(c.language, "reminder"), "reminder")
        c.reminded = stamp
    elif c.reminded and stamp >= c.posted + timedelta(minutes=settings.handoff_minutes):
        c.state = "waiting"
        c.escalated = stamp
        audit(s, c, "silent_handoff")


def sweep(t):
    stamp = now()
    with transaction() as s:
        tenant = s.get(Tenant, t, with_for_update=True)
        number = None
        if tenant.purpose == "demo" and (not tenant.scan_after or tenant.scan_after <= stamp):
            number = tenant.scan_page
            tenant.scan_after = stamp + timedelta(seconds=15)
    if number:
        rows, nxt = tms.page(t, number)
        for row in rows:
            try:
                dialogue.intake(t, row, auto=False)
            except tms.Problem as exc:
                if exc.code not in {"INVALID_NDR", "INVALID_AWB", "IDENTITY_CHANGED", "NDR_MISMATCH"}:
                    raise
                # One unusable record must not starve later pages. Revisit on the next scan.
                logging.getLogger("ndr").warning("Skipped TMS record on page %d (%s)", number, exc.code)
        with transaction() as s:
            tenant = s.get(Tenant, t, with_for_update=True)
            if tenant.scan_page == number:
                tenant.scan_page = nxt or 1
    # Historical sandbox records have no browser customer until first assignment.
    # Preserve their true posted/late timestamps while starting the simulation clock on view.
    timer = case((Case.attempted < Case.created - timedelta(minutes=30), Case.viewed), else_=Case.posted)
    with transaction() as s:
        pending = s.scalars(
            select(Case)
            .join(Contact, Contact.id == Case.contact)
            .where(
                Case.tenant == t,
                Contact.suppressed.is_(None),
                Case.state == "collect",
                Case.replied.is_(None),
                or_(
                    Case.posted.is_(None),
                    timer <= stamp - timedelta(minutes=settings.reminder_minutes),
                ),
                or_(
                    Case.reminded.is_(None),
                    timer <= stamp - timedelta(minutes=settings.handoff_minutes),
                ),
            )
            .order_by(Case.attempted)
            .limit(100)
            .with_for_update(skip_locked=True, of=Case)
        ).all()
        for c in pending:
            tick_case(s, c, stamp)


def recover():
    with transaction() as s:
        ids = s.scalars(
            select(Operation.id)
            .where(
                or_(
                    (Operation.state == "EXECUTING") & (Operation.lease < now()),
                    (Operation.state == "PENDING") & (Operation.created < now() - timedelta(seconds=90)),
                    (Operation.state == "UNKNOWN")
                    & or_(Operation.lease.is_(None), Operation.lease <= now()),
                )
            )
            .order_by(Operation.created)
            .limit(5)
        ).all()
    for op in ids:
        operations.execute(op, verify_only=True)


def card(c, stamp, suppressed=False):
    due = c.attempted + timedelta(minutes=30)
    seconds = (due - stamp).total_seconds()
    flag = (
        "suppressed"
        if suppressed
        else "posted"
        if c.posted
        else "held"
        if c.state != "collect"
        else "overdue"
        if seconds < 0
        else "urgent"
        if seconds <= 300
        else "due"
    )
    return {
        "id": c.id,
        "brand": c.brand,
        "suffix": c.suffix,
        "reason": c.reason,
        "language": c.language,
        "state": "stopped" if suppressed else c.state,
        "outcome": c.outcome,
        "version": c.version,
        "due_at": due,
        "attempted_at": c.attempted,
        "posted_at": c.posted,
        "reminded_at": c.reminded,
        "contact": flag,
        "claimed": bool(c.owner),
    }


def queue(t, reason=None, state=None, urgency=None, locale=None, offset=0, limit=25, suffix=None):
    stamp = now()
    with transaction() as s:
        query = (
            select(Case, Contact.suppressed)
            .join(Contact, Case.contact == Contact.id)
            .where(Case.tenant == t, Contact.tenant == t)
        )
        if reason:
            query = query.where(Case.reason == reason)
        if locale:
            query = query.where(Case.language == locale)
        if suffix:
            query = query.where(Case.suffix == suffix)
        rows = s.execute(query.order_by(Case.attempted, Case.id)).all()
        cards = [card(c, stamp, bool(blocked)) for c, blocked in rows]
    cards = [
        r for r in cards if (not state or r["state"] == state) and (not urgency or r["contact"] == urgency)
    ]
    cards.sort(
        key=lambda r: (
            {"overdue": 0, "urgent": 1, "due": 2}.get(r["contact"], 3),
            r["state"] not in ("review", "waiting"),
            r["due_at"].timestamp() if r["contact"] != "posted" else -r["posted_at"].timestamp(),
        )
    )
    return {"cases": cards[offset : offset + limit], "total": len(cards), "server_now": stamp}


def metrics(t):
    with transaction() as s:
        cases = s.scalars(select(Case).filter_by(tenant=t)).all()
        ops = s.scalars(select(Operation).filter_by(tenant=t)).all()
    shipped = {c.awb_ref for c in cases}
    corrected = {c.awb_ref for c in cases if c.outcome in ("address", "reattempt", "payment-mode")}
    returns = {c.awb_ref for c in cases if c.outcome == "rto"}
    durations = [(c.resolved - c.attempted).total_seconds() / 60 for c in cases if c.resolved]

    def count(attr):
        return len({c.awb_ref for c in cases if getattr(c, attr)})

    return {
        "total": len(shipped),
        "contacted": count("posted"),
        "responded": count("replied"),
        "resolved": count("resolved"),
        "rescued": len(corrected - returns),
        "rescued_pct": round(100 * len(corrected - returns) / len(shipped), 1) if shipped else None,
        "median_minutes": round(median(durations), 1) if durations else None,
        "handoffs": count("escalated"),
        "opt_out": sum(c.state == "stopped" for c in cases),
        "unknown": sum(op.state in ("UNKNOWN", "REVIEW") for op in ops),
        "failed": sum(op.state == "FAILED" for op in ops),
    }


def load_case(s, t, cid, lock=False):
    q = select(Case).filter_by(id=cid, tenant=t)
    c = s.scalar(q.with_for_update() if lock else q)
    if not c:
        raise tms.Problem("UNKNOWN_CASE", 404)
    return c


def detail(t, cid, owner):
    with transaction() as s:
        c = load_case(s, t, cid)
        blocked = bool(s.get(Contact, c.contact).suppressed)
        obj = card(c, now(), blocked)
        obj["mine"] = c.owner == owner
        obj["reclaimable"] = bool(c.owner and not active_owner(s, c))
        obj["events"] = [
            {
                "seq": e.seq,
                "at": e.created,
                "kind": e.kind,
                "role": e.role,
                "text": reveal(e.body) if e.role == "system" else mask(reveal(e.body)),
            }
            for e in s.scalars(select(Entry).filter_by(case_id=cid, tenant=t).order_by(Entry.seq))
        ]
        obj["operations"] = [
            {
                "id": op.id,
                "action": op.action,
                "state": op.state,
                "error": op.error,
                "attempts": [
                    {"at": a.created, "phase": a.phase, "result": a.result}
                    for a in s.scalars(select(Attempt).filter_by(operation=op.id).order_by(Attempt.created))
                ],
            }
            for op in s.scalars(
                select(Operation).filter_by(case_id=cid, tenant=t).order_by(Operation.created)
            )
        ]
        obj["replies"] = {k: say(c.language, k) for k in SAFE_REPLIES}
        return obj


def mask(text):
    import re

    if re.search(r"\d{3}|@|https?://|flat |house |street|landmark|pincode", text, re.IGNORECASE):
        return "[Private details hidden]"
    return text


def active_owner(s, c):
    return s.scalar(
        select(Grant.id).where(
            Grant.id == c.owner, Grant.tenant == c.tenant, Grant.purpose == "ops", Grant.expires > now()
        )
    )


def manage(t, cid, owner, action, version, reply=None):
    with transaction() as s:
        c = load_case(s, t, cid, True)
        if c.version != version:
            raise tms.Problem("STALE_VIEW", 409)
        if s.get(Contact, c.contact, with_for_update=True).suppressed:
            raise tms.Problem("SUPPRESSED", 409)
        if action == "claim":
            if (c.owner and active_owner(s, c)) or c.state in ("resolved", "closed", "stopped", "writing"):
                raise tms.Problem("NOT_CLAIMABLE", 409)
            if c.owner:
                audit(s, c, "owner_session_expired")
            c.owner = owner
            c.draft = None
            c.escalated = c.escalated or now()
            if c.state != "review":
                c.state = "human"
        elif c.owner != owner:
            raise tms.Problem("NOT_OWNER", 403)
        elif action == "release":
            c.owner = None
            if c.state not in ("review", "resolved", "closed"):
                c.state = "waiting"
        elif action == "reply":
            if reply not in SAFE_REPLIES:
                raise tms.Problem("UNAPPROVED_COPY", 422)
            dialogue.publish(s, c, say(c.language, reply), role="operator")
            if not c.posted:
                c.posted = now()
        else:
            raise tms.Problem("UNKNOWN_ACTION", 404)
        audit(s, c, "desk_" + action, digest(owner)[:8])
    return detail(t, cid, owner)

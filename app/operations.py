"""Write-ahead ledger. A TMS acknowledgement is never sufficient evidence."""

import random
import time
from datetime import timedelta

from sqlalchemy import func, select

from . import tms
from .config import digest, reveal, seal
from .db import Attempt, Case, Contact, Entry, Operation, audit, now, transaction
from .language import say, summary
from .policy import valid_target

EVENTS = {
    "reattempt": "REATTEMPT_SCHEDULED",
    "address": "ADDRESS_UPDATED",
    "rto": "RTO_CONFIRMED",
    "payment-mode": "PAYMENT_LINK_SENT",
    "opt-out": "CUSTOMER_OPTED_OUT",
}
ACTIVE = ("PENDING", "EXECUTING", "UNKNOWN", "REVIEW")


def queue(s, c, action, payload):
    """Caller holds the case lock. Never mutate a proposal after consent."""
    if not valid_target(action, payload):
        raise tms.Problem("INVALID_PROPOSAL", 409)
    s.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(c.awb_ref, 0))))
    ref = digest(c.tenant, c.ndr_ref, c.revision, action, payload)
    prior = s.scalars(
        select(Operation).where(Operation.tenant == c.tenant, Operation.awb_ref == c.awb_ref)
    ).all()
    for op in prior:
        if op.fingerprint == ref or action == op.action == "opt-out":
            return op.id
        if action != "opt-out" and (op.state in ACTIVE or (op.case_id == c.id and op.state == "SUCCEEDED")):
            raise tms.Problem("CONFLICTING_OPERATION", 409)
    op = Operation(
        case_id=c.id,
        tenant=c.tenant,
        awb_ref=c.awb_ref,
        action=action,
        payload=seal(payload),
        fingerprint=ref,
        revision=c.revision,
    )
    s.add(op)
    audit(s, c, "operation_queued", action)
    s.flush()
    return op.id


def count_effect(snapshot, action):
    return sum(
        event.get("event") == EVENTS[action] for event in snapshot["timeline"] if isinstance(event, dict)
    )


def matches(snapshot, action, payload):
    if action == "reattempt":
        return snapshot.get("status") == EVENTS[action] and snapshot.get("next_attempt") == {
            k: payload[k] for k in ("date", "slot")
        }
    if action == "address":
        return all((snapshot.get("address") or {}).get(k) == v for k, v in payload.items())
    if action == "payment-mode":
        return snapshot.get("payment_mode") == "PREPAID_PENDING"
    if action == "rto":
        return snapshot.get("status") == "RTO_CONFIRMED"
    return snapshot.get("opted_out") is True


def eligible(snapshot, action):
    if action == "opt-out":
        return True
    return (
        snapshot.get("status") == "NDR"
        and not snapshot["opted_out"]
        and not snapshot.get("next_attempt")
        and (action != "payment-mode" or snapshot.get("payment_mode") == "COD")
    )


def record(op, phase, result):
    with transaction() as s:
        s.add(Attempt(operation=op.id, phase=phase, result=result, generation=op.generation))


def finish(op, state, error=None):
    with transaction() as s:
        c = s.get(Case, op.case_id, with_for_update=True)
        current = s.get(Operation, op.id, with_for_update=True)
        if current.generation != op.generation:
            return current.state
        if state == "UNKNOWN" and current.generation >= 3:
            state = "REVIEW"
        current.state = state
        current.error = error
        current.lease = now() + timedelta(seconds=30 * current.generation) if state == "UNKNOWN" else None
        if state == "SUCCEEDED":
            current.verified = now()
            if op.action != "opt-out":
                c.outcome = op.action
                c.resolved = now()
                if c.state != "stopped":
                    c.state = "resolved"
            audit(s, c, "verified", EVENTS[op.action])
            # Commit the receipt with the decision, including a successful read after restart.
            if (
                op.action != "opt-out"
                and not c.owner
                and c.state == "resolved"
                and not s.get(Contact, c.contact, with_for_update=True).suppressed
            ):
                receipt = "verified:" + op.id
                if not s.scalar(select(Entry.id).filter_by(case_id=c.id, ref=receipt)):
                    text = say(
                        c.language, op.action + "_ok", summary(c.language, op.action, reveal(op.payload))
                    )
                    audit(s, c, "message", text, "bot", receipt)
        else:
            if c.state != "stopped":
                c.state = "review"
                c.escalated = c.escalated or now()
            audit(s, c, "operation_" + state.lower(), error)
        return state


def authorize(op, baseline):
    with transaction() as s:
        c = s.get(Case, op.case_id, with_for_update=True)
        current = s.get(Operation, op.id, with_for_update=True)
        if current.generation != op.generation:
            return False
        if op.action != "opt-out" and (
            c.state != "writing" or c.owner or s.get(Contact, c.contact).suppressed
        ):
            return False
        if not current.baseline:
            current.baseline = seal(baseline)
        s.add(Attempt(operation=op.id, phase="dispatch", result="STARTED", generation=op.generation))
        audit(s, c, "dispatch", op.action)
        return True


def execute(op_id, verify_only=False):
    """Only a freshly claimed operation can send. Recovery of abandoned work reads only."""
    with transaction() as s:
        op = s.get(Operation, op_id, with_for_update=True)
        if op.state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            return op.state
        if op.lease and op.lease > now():
            return "EXECUTING"
        if op.state != "PENDING":
            verify_only = True
        op.state = "EXECUTING"
        op.generation += 1
        op.lease = now() + timedelta(seconds=100)
        case = s.get(Case, op.case_id)
        awb = reveal(case.context)["awb"]
        payload = reveal(op.payload)
        urgent = op.action == "opt-out"
        baseline = reveal(op.baseline) if op.baseline else None

    def read():
        return tms.shipment(op.tenant, awb, urgent)

    try:
        if not verify_only:
            baseline = read()
            record(op, "preflight", baseline.get("status", "unknown"))
            if urgent and baseline["opted_out"]:
                return finish(op, "SUCCEEDED")
            if not eligible(baseline, op.action) or matches(baseline, op.action, payload):
                return finish(op, "REVIEW", "STALE_SHIPMENT")
            if op.action == "address" and not tms.serviceable(op.tenant, payload["pincode"]):
                return finish(op, "FAILED", "PIN_REJECTED")
            if not valid_target(op.action, payload):
                return finish(op, "FAILED", "EXPIRED_TARGET")
        if baseline is None:
            return finish(op, "REVIEW", "MISSING_BASELINE")
        # Never retry an acknowledgement or conflict as a write. A stale read can
        # catch up on the second observation. A 5xx is ambiguous until read-back.
        allow_send = not verify_only
        failure = None
        for index in range(3):
            if index:
                time.sleep(random.uniform(0.25, 0.6) * 2 ** (index - 1))
            if allow_send:
                if not valid_target(op.action, payload):
                    return finish(op, "REVIEW", "EXPIRED_TARGET")
                if not authorize(op, baseline):
                    return finish(op, "REVIEW" if index else "CANCELLED", "OWNERSHIP_CHANGED")
                try:
                    tms.write(op.tenant, awb, op.action, payload, op.remote_key)
                    record(op, "write", "ACK")
                    allow_send = False
                    failure = None
                except tms.Problem as exc:
                    record(op, "write", exc.code)
                    if not index and exc.status in (400, 401, 403, 404, 422):
                        return finish(op, "FAILED", exc.code)
                    failure = exc.code
                    allow_send = exc.code.startswith("TMS_5") or exc.code == "TMS_UNREACHABLE"
            fresh = read()
            delta = count_effect(fresh, op.action) - count_effect(baseline, op.action)
            exact = matches(fresh, op.action, payload)
            record(op, "verify", f"events={delta},match={exact}")
            if exact and delta == 1:
                return finish(op, "SUCCEEDED")
            if verify_only or delta or fresh != baseline or not valid_target(op.action, payload):
                break
            if not allow_send and index >= 1:
                break
        return finish(op, "REVIEW", failure or "AMBIGUOUS_EFFECT")
    except tms.Problem as exc:
        record(op, "uncertain", exc.code)
        return finish(op, "UNKNOWN", exc.code)

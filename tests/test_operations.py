from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import select

from app import operations, policy, tms
from app.config import seal
from app.db import Case, Contact, Operation, now, transaction


@pytest.fixture
def queued():
    t = tms.tenant_for("sample", "eval")
    with transaction() as s:
        p = Contact(tenant=t, phone_ref="test")
        s.add(p)
        s.flush()
        c = Case(
            tenant=t,
            contact=p.id,
            ndr_ref="a",
            awb_ref="b",
            suffix="test",
            reason="sample",
            brand="test",
            context=seal({"awb": "test"}),
            attempted=now(),
            state="writing",
        )
        s.add(c)
        s.flush()
        day = next(day for day in policy.slots() if day["slots"])
        return operations.queue(s, c, "reattempt", {"date": day["date"], "slot": "morning", "note": "test"})


def test_parallel_lost_response(monkeypatch, queued):
    calls = []
    before = {"status": "NDR", "timeline": [], "opted_out": False}
    live = before.copy()
    monkeypatch.setattr(tms, "shipment", lambda *a: live.copy())

    def write(t, awb, action, payload, key):
        calls.append(key)
        live.update(
            status="REATTEMPT_SCHEDULED",
            next_attempt={"date": payload["date"], "slot": "morning"},
            timeline=[{"event": "REATTEMPT_SCHEDULED"}],
        )
        raise tms.Problem("LOST")

    monkeypatch.setattr(tms, "write", write)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(operations.execute, [queued, queued]))
    assert operations.execute(queued) == "SUCCEEDED"
    assert len(calls) == 1


def test_stale_ack(monkeypatch, queued):
    calls = []
    monkeypatch.setattr(tms, "shipment", lambda *a: {"status": "NDR", "timeline": [], "opted_out": False})
    monkeypatch.setattr(tms, "write", lambda *args: calls.append(args[-1]))
    assert operations.execute(queued) == "REVIEW"
    assert len(calls) == 2 and len(set(calls)) == 1
    assert operations.execute(queued) == "REVIEW"
    assert len(calls) == 2


def test_expired_lease_never_resends(queued, monkeypatch):
    with transaction() as s:
        op = s.scalar(select(Operation))
        op.lease = now() - timedelta(seconds=1)
        op.state = "EXECUTING"
    monkeypatch.setattr(tms, "write", lambda *a: pytest.fail("sent twice"))
    assert operations.execute(queued) == "REVIEW"


def test_late_verification_commits_one_receipt(monkeypatch, queued):
    from app.config import reveal
    from app.db import Entry

    initial = {"timeline": [], "opted_out": False, "status": "NDR"}
    reads = [initial]
    writes = []

    def get(*args):
        if not reads:
            raise tms.Problem("TMS_UNAVAILABLE")
        return reads.pop()

    monkeypatch.setattr(tms, "shipment", get)
    monkeypatch.setattr(tms, "write", lambda *a: writes.append(a[3]))
    assert operations.execute(queued) == "UNKNOWN"
    with transaction() as s:
        s.get(Operation, queued).lease = now() - timedelta(seconds=1)
    reads.append(
        dict(
            initial,
            timeline=[{"event": "REATTEMPT_SCHEDULED"}],
            status="REATTEMPT_SCHEDULED",
            next_attempt={k: writes[0][k] for k in ("date", "slot")},
        )
    )
    from app import desk

    desk.recover()
    desk.recover()
    with transaction() as s:
        bot = s.scalars(select(Entry).filter_by(role="bot")).all()
        assert len(writes) == len(bot) == 1
        assert "scheduled" in reveal(bot[0].body)
        assert s.get(Operation, queued).state == "SUCCEEDED"

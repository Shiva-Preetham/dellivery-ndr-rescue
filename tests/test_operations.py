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

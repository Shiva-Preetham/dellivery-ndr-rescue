"""Explicit opt-in. Creates one isolated sandbox tenant and mutates synthetic shipments."""

import os
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import operations, policy, tms
from app.config import reveal
from app.db import Operation, transaction
from app.main import app


@pytest.mark.skipif(os.getenv("RUN_TMS_SANDBOX") != "1", reason="live sandbox disabled")
def test_live(monkeypatch):
    response = tms.client.post("sandbox/tenants", json={"name": "NDR integration checks"})
    response.raise_for_status()
    key = response.json()["api_key"]
    tenant = tms.tenant_for(key, "eval")
    rows, nxt = tms.page(tenant)
    assert nxt
    when = next(day["date"] for day in policy.slots()[1:] if day["slots"])
    samples = [
        (0, when + " morning", "reattempt"),
        (1, "Flat 12, Lake Road, near museum, 560038", "address"),
        (2, "return my order", "rto"),
        (3, when + " evening", "reattempt"),
        (4, "pay online", "payment-mode"),
        (0, "STOP", "opt-out"),
    ]
    failures = []
    real_write = tms.write
    lost = []

    def discard_first_ack(*args):
        result = real_write(*args)
        if not lost:
            lost.append(True)
            raise tms.Problem("SIMULATED_LOST_ACK")
        return result

    monkeypatch.setattr(tms, "write", discard_first_ack)
    with TestClient(app) as api:
        for i, (reason, text, action) in enumerate(samples):
            if i == 3:
                time.sleep(61)
            row = next(r for r in rows if r["reason_code"] == tms.REASONS[reason])
            rows.remove(row)
            awb = row["awb"]
            base = "/api/eval/conversations"
            opened = api.post(base, json={"awb": awb, "tms_api_key": key})
            assert opened.status_code == 200 and opened.json()["messages"]
            path = base + "/" + opened.json()["conversation_id"] + "/messages"
            reply = api.post(path, json={"text": text})
            if action != "opt-out":
                reply = api.post(path, json={"text": "confirm"})
            api.post(path, json={"text": "confirm"})
            fresh = tms.shipment(tenant, awb)
            with transaction() as s:
                ops = s.scalars(
                    select(Operation).filter_by(tenant=tenant, awb_ref=tms.digest(tenant, awb))
                ).all()
                valid = (
                    len(ops) == 1
                    and ops[0].action == action
                    and ops[0].state == "SUCCEEDED"
                    and operations.matches(fresh, action, reveal(ops[0].payload))
                    and operations.count_effect(fresh, action) == 1
                )
            if not valid or reply.status_code != 200 or not reply.json()["messages"]:
                failures.append((action, reply.status_code, [(op.state, op.error) for op in ops]))
            else:
                print(tms.REASONS[reason], action, "verified once", flush=True)
    assert lost and not failures

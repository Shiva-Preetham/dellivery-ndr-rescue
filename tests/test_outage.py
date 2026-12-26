"""Drive the evaluator contract, Postgres ledger and real HTTP adapter with controlled TMS faults."""

import json
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import operations, policy, tms
from app.db import Attempt, Case, Operation, transaction
from app.main import app


@pytest.mark.parametrize(
    "mode,writes,verified",
    [
        ("outage", 3, False),
        ("recovers", 3, True),
        ("lost", 1, True),
        ("conflict", 1, False),
        ("concurrent_edit", 1, False),
        ("rejected", 1, False),
        ("stale_ack", 1, False),
        ("slow_read", 1, True),
    ],
)
def test_write_evidence(monkeypatch, mode, writes, verified):
    monkeypatch.setattr(policy, "today", lambda: date(2026, 12, 21))
    waits = []
    monkeypatch.setattr(operations.time, "sleep", waits.append)
    posts = []
    snapshot = {"awb": "sample", "status": "NDR", "timeline": [], "opted_out": False}
    event = {"event": "REATTEMPT_SCHEDULED"}
    booked = {
        "status": event["event"],
        "timeline": [event],
        "next_attempt": {"date": "2026-12-22", "slot": "morning"},
    }

    def respond(req):
        assert req.headers["authorization"] == "Bearer isolated"
        if req.url.path == "/v1/ndr":
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "awb": "sample",
                            "customer": {},
                            "brand": "Sample",
                            "ndr_id": "first",
                            "reason_code": tms.REASONS[0],
                            "attempted_at": "2026-12-21T11:00:00+05:30",
                        }
                    ]
                },
            )
        if req.method == "GET":
            assert req.url.path == "/v1/shipments/sample"
            response = httpx.Response(200, json=snapshot)
            if posts and mode == "slow_read":
                snapshot.update(booked)
            return response
        assert req.url.path == "/v1/shipments/sample/reattempt"
        posts.append((req.headers["Idempotency-Key"], req.content))
        assert json.loads(req.content)["slot"] == "morning"
        if mode == "lost":
            snapshot.update(booked)
        if mode == "concurrent_edit":
            snapshot["payment_mode"] = "PREPAID_PENDING"
        if mode in ("slow_read", "stale_ack") or (mode == "recovers" and len(posts) == 3):
            if mode == "recovers":
                snapshot.update(booked)
            return httpx.Response(200, json=booked)
        return httpx.Response(
            {"conflict": 409, "rejected": 422}.get(mode, 500), json={"error": "private diagnostic"}
        )

    with (
        httpx.Client(transport=httpx.MockTransport(respond), base_url=tms.BASE) as client,
        TestClient(app) as browser,
    ):
        monkeypatch.setattr(tms, "client", client)
        url = "/api/eval/conversations"
        opened = browser.post(url, json={"awb": "sample", "tms_api_key": "isolated"})
        path = url + "/" + opened.json()["conversation_id"] + "/messages"
        browser.post(path, json={"text": "tomorrow morning"})
        assert not posts
        result = browser.post(path, json={"text": "confirm"})
        assert result.status_code == (200 if verified else 503)
        assert ("scheduled" in result.text) == verified
        assert "private diagnostic" not in result.text
        browser.post(path, json={"text": "confirm"})
        assert len(posts) == writes and len(set(posts)) == 1
        if writes == 3:
            assert len(waits) == 2 and 0.25 <= waits[0] <= 0.6 and 0.5 <= waits[1] <= 1.2
        with transaction() as s:
            op = s.scalar(select(Operation))
            assert (op.state == "SUCCEEDED") == verified
            assert (s.scalar(select(Case)).resolved is not None) == verified
            assert op.remote_key == posts[0][0]
            if mode == "outage":
                assert op.error == "TMS_500"
                assert len(s.scalars(select(Attempt).filter_by(phase="write", result="TMS_500")).all()) == 3

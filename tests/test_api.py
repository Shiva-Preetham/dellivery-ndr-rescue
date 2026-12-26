from uuid import uuid4

from fastapi.testclient import TestClient

from app import desk, dialogue, tms
from app.config import settings
from app.main import app

from .fake import Sandbox

HEAD = {"Origin": settings.public_origin, "X-NDR": "1"}


def test_evaluation(monkeypatch):
    server = Sandbox(monkeypatch)
    tenant = tms.tenant_for("sample", "eval")
    server.add(tenant, "trial", "COD_NOT_READY")
    with TestClient(app) as browser:
        url = "/api/eval/conversations"
        r = browser.post(url, json={"awb": "trial", "tms_api_key": "sample"})
        assert r.status_code == 200, r.text
        assert "sample" not in r.text
        cid = r.json()["conversation_id"]
        path = f"{url}/{cid}/messages"
        assert browser.post(path, json={"text": "online please"}).json()["messages"]
        assert not server.calls
        assert "pending" in browser.post(path, json={"text": "yes"}).json()["messages"][0]["text"]
        assert len(server.calls) == 1
        assert browser.post(url, json={"awb": "trial", "tms_api_key": "wrong"}).status_code == 404
        assert browser.post(url, json={"tms_api_key": "private"}).json() == {
            "error": {"code": "INVALID_INPUT"}
        }
        assert browser.post(f"{url}/invalid/messages", json={"text": "STOP"}).status_code == 404
        assert browser.get("/api/ops/cases").status_code == 401
        assert browser.get("/api/chat").status_code == 401


def test_browser_boundary(monkeypatch):
    sandbox = Sandbox(monkeypatch)
    tenant = desk.demo()
    row = sandbox.add(tenant, "trial", "FUTURE_DELIVERY_REQUESTED", "te")
    dialogue.intake(tenant, row, auto=False)
    with TestClient(app) as browser:
        data = {"reason": row["reason_code"], "locale": "te"}
        assert browser.post("/api/demo/session", json=data).status_code == 403
        browser.headers.update(HEAD)
        session = browser.post("/api/demo/session", json=data)
        assert session.status_code == 200, session.text
        current = session.json()
        browser.headers["X-Case"] = "old-tab"
        assert browser.post("/api/chat/stop", json={"request_id": str(uuid4())}).status_code == 409
        assert not sandbox.calls
        browser.headers["X-Case"] = current["id"]
        assert current["language"] == "te"
        choices = browser.get("/api/chat/slots").json()
        day = next(d for d in choices["days"] if d["slots"])
        selection = {
            "version": current["version"],
            "request_id": str(uuid4()),
            "policy_version": choices["policy_version"],
            "date": day["date"],
            "slot": "morning",
        }
        proposal = browser.post("/api/chat/selection", json=selection).json()
        assert proposal["state"] == "confirm"
        assert not sandbox.calls
        assert (
            browser.post(
                "/api/chat/decision",
                json={
                    "request_id": str(uuid4()),
                    "version": proposal["version"],
                    "decision": "confirm",
                    "revision": proposal["revision"],
                },
            ).json()["state"]
            == "resolved"
        )
        assert browser.post("/api/ops/session", json={"password": "wrong"}).status_code == 401
        assert browser.post(
            "/api/ops/session", json={"password": settings.ops_password.get_secret_value()}
        ).is_success
        assert browser.get("/api/ops/metrics").json()["rescued"] == 1
        assert browser.delete("/api/ops/session").is_success
        assert browser.get("/api/ops/metrics").status_code == 401


def test_demo_replenishes_without_reopening_handoffs(monkeypatch):
    server = Sandbox(monkeypatch)
    tenant = desk.demo()
    row = server.add(tenant, "fresh", "CUSTOMER_REFUSED")
    calls = []

    def feed(t, number):
        assert t == tenant and number == 1
        calls.append(row["reason_code"])
        return [row], None

    monkeypatch.setattr(tms, "page", feed)
    with TestClient(app, headers=HEAD) as b:
        response = b.post("/api/demo/session", json={"reason": row["reason_code"]})
        assert response.status_code == 200
        assert calls == ["CUSTOMER_REFUSED"]
        assert response.json()["state"] == "collect"

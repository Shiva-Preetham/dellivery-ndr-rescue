from datetime import date

import pytest

from app import dialogue, policy, tms
from app.db import Case, transaction

from .fake import Sandbox


@pytest.mark.parametrize(
    "reason,text,confirm,action",
    [
        ("CUSTOMER_NOT_REACHABLE", "Tomorrow morning", "yes", "reattempt"),
        ("FUTURE_DELIVERY_REQUESTED", "రేపు ఉదయం", "అవును", "reattempt"),
        ("ADDRESS_ISSUE", "Flat 74, Park Street, near library, 411021", "confirm", "address"),
        ("COD_NOT_READY", "online payment", "yes", "payment-mode"),
        ("CUSTOMER_REFUSED", "return my order", "yes", "rto"),
    ],
)
def test_flow(monkeypatch, reason, text, confirm, action):
    monkeypatch.setattr(policy, "today", lambda: date(2026, 12, 21))
    server = Sandbox(monkeypatch)
    t = tms.tenant_for("sample", "eval")
    server.add(t, "trial", reason)
    cid, opening = dialogue.start(t, "trial")
    assert opening
    assert dialogue.turn(t, cid, text)
    assert not server.calls
    assert dialogue.turn(t, cid, confirm)
    dialogue.turn(t, cid, confirm)
    assert [r[1] for r in server.calls] == [action]
    with transaction() as s:
        c = s.get(Case, cid)
        assert c.state == "resolved" and c.outcome == action
        assert len(dialogue.messages(s, c)) >= 5


def test_optout(monkeypatch):
    server = Sandbox(monkeypatch)
    t = tms.tenant_for("sample", "eval")
    server.add(t, "trial", "ADDRESS_ISSUE")
    cid, _ = dialogue.start(t, "trial")
    assert dialogue.turn(t, cid, "STOP")
    assert not dialogue.turn(t, cid, "yes")
    assert not dialogue.start(t, "trial")[1]
    assert [r[1] for r in server.calls] == ["opt-out"]


def test_pin_change(monkeypatch):
    server = Sandbox(monkeypatch)
    t = tms.tenant_for("sample", "eval")
    server.add(t, "trial", "ADDRESS_ISSUE")
    cid, _ = dialogue.start(t, "trial")
    assert "PIN" in dialogue.turn(t, cid, "Flat 4, Park, near museum, 41102")[0]
    assert "museum" in dialogue.turn(t, cid, "sorry 411021")[0]
    dialogue.turn(t, cid, "yes")
    assert server.calls[0][2]["pincode"] == "411021"

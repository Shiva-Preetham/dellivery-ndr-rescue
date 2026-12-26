from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from app import desk, dialogue, tms
from app.db import Case, now, transaction

from .fake import Sandbox


def test_queue(monkeypatch):
    t = tms.tenant_for("demo-fixture", "demo")
    row = Sandbox(monkeypatch).add(t, "sample", "CUSTOMER_REFUSED")
    row["attempted_at"] = (now() - timedelta(minutes=31)).isoformat()
    cid, _ = dialogue.intake(t, row, auto=False)
    assert desk.queue(t)["cases"][0]["contact"] == "overdue"
    with transaction() as s:
        c = s.get(Case, cid, with_for_update=True)
        desk.tick_case(s, c, now())
        desk.tick_case(s, c, now() + timedelta(minutes=31))
        desk.tick_case(s, c, now() + timedelta(minutes=32))
        desk.tick_case(s, c, now() + timedelta(minutes=61))
    assert desk.metrics(t)["handoffs"] == 1
    assert len([e for e in desk.detail(t, cid, "x")["events"] if e["role"] == "bot"]) == 2


def test_race(monkeypatch):
    t = tms.tenant_for("sample", "eval")
    server = Sandbox(monkeypatch)
    server.add(t, "sample", "ADDRESS_ISSUE")
    cid, _ = dialogue.start(t, "sample")
    v = desk.detail(t, cid, "a")["version"]

    def try_claim(owner):
        try:
            desk.manage(t, cid, owner, "claim", v)
            return owner
        except tms.Problem:
            return None

    with ThreadPoolExecutor(2) as pool:
        result = list(pool.map(try_claim, ["one", "two"]))
    assert result.count(None) == 1
    owner = next(x for x in result if x)
    assert not dialogue.turn(t, cid, "hello")
    info = desk.detail(t, cid, owner)
    assert info["mine"]
    desk.manage(t, cid, owner, "reply", info["version"], "address")
    assert desk.detail(t, cid, owner)["events"][-2]["role"] == "operator"
    assert desk.queue(tms.tenant_for("other", "eval"))["total"] == 0


def test_mixed_queue_and_reclaim(monkeypatch):
    t = desk.demo()
    server = Sandbox(monkeypatch)
    for awb in ("example-0001", "example-0002"):
        server.add(t, awb, "ADDRESS_ISSUE")
        cid, _ = dialogue.start(t, awb)
    dialogue.turn(t, cid, "STOP")
    assert desk.queue(t)["total"] == 2
    row = desk.queue(t, suffix="0001")["cases"][0]
    held = desk.manage(t, row["id"], "expired", "claim", row["version"])
    assert held["reclaimable"]
    assert desk.manage(t, row["id"], "new", "claim", held["version"])["mine"]
    assert not dialogue.turn(t, row["id"], "yes")


def test_bad_record_does_not_block_following_page(monkeypatch, caplog):
    server = Sandbox(monkeypatch)
    t = desk.demo()
    row = server.add(t, "safe", "CUSTOMER_NOT_REACHABLE")
    monkeypatch.setattr(tms, "page", lambda *a: ([{"awb": "secret_name", "address": None}, row], 2))
    desk.sweep(t)
    assert desk.metrics(t)["contacted"] == 1
    assert "secret_name" not in caplog.text
    from app.db import Tenant

    with transaction() as s:
        assert s.get(Tenant, t).scan_page == 2


def test_new_start_cannot_reopen_changed_shipment(monkeypatch):
    server = Sandbox(monkeypatch)
    t = tms.tenant_for("example", "eval")
    server.add(t, "trial", "CUSTOMER_REFUSED")
    cid, _ = dialogue.start(t, "trial")
    dialogue.turn(t, cid, "return my order")
    server.snapshots[t, "trial"]["status"] = "RTO_CONFIRMED"
    assert dialogue.start(t, "trial") == (cid, [])
    dialogue.turn(t, cid, "yes")
    assert not server.calls
    assert desk.detail(t, cid, "none")["state"] == "closed"

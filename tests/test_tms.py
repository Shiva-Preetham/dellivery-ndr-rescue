import httpx
import pytest

from app import tms


def client(monkeypatch, handler):
    monkeypatch.setattr(
        tms, "client", httpx.Client(transport=httpx.MockTransport(handler), base_url=tms.BASE)
    )
    return tms.tenant_for("sample", "eval")


def test_page_and_retry(monkeypatch):
    seen = []

    def serve(r):
        assert r.headers["authorization"] == "Bearer sample"
        seen.append(r.url.params["page"])
        if len(seen) == 1:
            return httpx.Response(500)
        return httpx.Response(200, json={"data": [], "next_page": 2 if seen[-1] == "1" else None})

    t = client(monkeypatch, serve)
    assert tms.page(t) == ([], 2)
    assert tms.page(t, 2) == ([], None)
    assert seen == ["1", "1", "2"]
    with pytest.raises(tms.Problem):
        tms.tenant_for("sample", "demo")


def test_throttle(monkeypatch):
    seen = []

    def serve(r):
        seen.append(r)
        return httpx.Response(429, headers={"Retry-After": "10"})

    t = client(monkeypatch, serve)
    for _ in range(2):
        with pytest.raises(tms.Problem, match="RATE_LIMIT"):
            tms.page(t)
    assert len(seen) == 1


def test_timeout_and_mismatch(monkeypatch):
    seen = []

    def serve(r):
        seen.append(r)
        if r.method == "POST":
            raise httpx.ReadTimeout("lost")
        return httpx.Response(200, json={"data": [{"awb": "other"}]})

    t = client(monkeypatch, serve)
    with pytest.raises(tms.Problem, match="UNREACHABLE"):
        tms.write(t, "abc", "rto", {}, "stable")
    assert len(seen) == 1
    with pytest.raises(tms.Problem, match="AMBIGUOUS"):
        tms.ndr(t, "abc")
    with pytest.raises(tms.Problem, match="INVALID_AWB"):
        tms.shipment(t, "../test")
    assert not tms.serviceable(t, "41102")


def test_quota():
    t = tms.tenant_for("one", "eval")
    for _ in range(26):
        tms.reserve(t, "normal")
    with pytest.raises(tms.Problem):
        tms.reserve(t, "normal")
    for _ in range(4):
        tms.reserve(t, "urgent")
    with pytest.raises(tms.Problem):
        tms.reserve(t, "urgent")
    assert tms.reserve(tms.tenant_for("two", "eval"), "normal") == "two"

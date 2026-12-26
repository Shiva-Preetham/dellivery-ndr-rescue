import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings, settings
from app.main import app


@pytest.mark.parametrize(
    "origin,secure",
    [
        ("https://example.org/login", True),
        ("http://example.org", True),
        ("https://example.org", False),
        ("http://localhost@example.org", False),
        ("https://example.org/", True),
        ("https://example.org?abc", True),
    ],
)
def test_reject_unsafe_public_settings(origin, secure):
    with pytest.raises(ValidationError) as error:
        Settings(public_origin=origin, secure_cookies=secure, ops_password="never-print-this-value")
    assert "never-print-this-value" not in str(error.value)


def test_secure_release(monkeypatch):
    origin = "https://demo.example.org"
    monkeypatch.setattr(settings, "public_origin", origin)
    monkeypatch.setattr(settings, "secure_cookies", True)
    with TestClient(app, base_url=origin) as b:
        for path in ["/", "/ops", "/health/live", "/health/ready", "/static/chat.js"]:
            r = b.get(path)
            assert r.is_success
            assert "max-age" in r.headers["strict-transport-security"]
            assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        b.headers.update({"Origin": origin, "X-NDR": "1"})
        ok = b.post("/api/ops/session", json={"password": settings.ops_password.get_secret_value()})
        cookie = ok.headers["set-cookie"].lower()
        assert all(x in cookie for x in ("secure", "httponly", "samesite=strict"))
        assert b.get("/api/ops/metrics").status_code == 200
        assert b.delete("/api/ops/session").is_success
        assert b.get("/api/ops/metrics").status_code == 401


def test_limits_errors_and_secrets():
    with TestClient(app) as b:
        payload = {"password": "must-never-be-echoed"}
        assert b.post("/api/ops/session", json=payload).status_code == 403
        b.headers.update({"Origin": settings.public_origin, "X-NDR": "1"})
        huge = b.post("/api/ops/session", json={"password": "a" * 20000})
        assert huge.status_code == 413 and huge.headers["cache-control"] == "no-store"
        for _ in range(10):
            assert b.post("/api/ops/session", json=payload).status_code == 401
        limited = b.post("/api/ops/session", json=payload)
        assert limited.status_code == 429 and int(limited.headers["retry-after"]) > 0
        assert payload["password"] not in limited.text
        assert (
            b.post(
                "/api/chat/stop", json={"request_id": "00000000-0000-4000-a000-000000000000"}
            ).status_code
            == 401
        )


def test_preflight(monkeypatch, capsys):
    from app import desk, preflight, tms

    from .fake import Sandbox

    with pytest.raises(tms.Problem, match="PUBLIC_HTTPS_REQUIRED"):
        preflight.checks()
    monkeypatch.setattr(settings, "secure_cookies", True)
    monkeypatch.setattr(settings, "public_origin", "https://demo.example.org")
    monkeypatch.setattr(settings, "jobs_enabled", True)
    fake = Sandbox(monkeypatch)
    sample = fake.add(desk.demo(), "private-reference", "COD_NOT_READY")
    monkeypatch.setattr(tms, "page", lambda t: ([sample], None))
    preflight.checks()
    assert "private-reference" not in capsys.readouterr().out
    assert not fake.calls
    monkeypatch.setattr(tms, "page", lambda t: ([dict(sample, ndr_id="changed")], None))
    with pytest.raises(tms.Problem, match="INCONSISTENT_TMS"):
        preflight.checks()


def test_platform_origin(monkeypatch):
    monkeypatch.delenv("PUBLIC_ORIGIN", raising=False)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.onrender.com")
    assert Settings(_env_file=None, secure_cookies=True).public_origin == "https://example.onrender.com"
    assert (
        Settings(_env_file=None, secure_cookies=True, public_origin="https://example.org").public_origin
        == "https://example.org"
    )


def test_single_service_start(monkeypatch):
    from app import serve

    calls = []
    monkeypatch.setenv("PORT", "9578")
    monkeypatch.setenv("MIGRATE_ON_START", "true")
    monkeypatch.setattr(serve.command, "upgrade", lambda config, version: calls.append(version))
    monkeypatch.setattr(serve.uvicorn, "run", lambda target, **opts: calls.append(opts["port"]))
    assert serve.start() == 0
    assert calls == ["head", 9578]
    monkeypatch.setenv("MIGRATE_ON_START", "false")
    assert serve.start() == 0
    assert calls == ["head", 9578, 9578]

"""Two separate ASGI processes share only environment and PostgreSQL, with no TMS writes."""

import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from uuid import uuid4

import httpx

from app import desk, dialogue

from .fake import Sandbox


@contextmanager
def server(port, browser):
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
        ],
        env={**os.environ, "PUBLIC_ORIGIN": str(browser.base_url).rstrip("/"), "JOBS_ENABLED": "false"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Local worker failed to start")
            try:
                if browser.get("/health/ready", timeout=0.5).is_success:
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("Timed out waiting for PostgreSQL readiness")
        yield
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_unconfirmed_restart(monkeypatch):
    sandbox = Sandbox(monkeypatch)
    tenant = desk.demo()
    row = sandbox.add(tenant, "restart", "CUSTOMER_REFUSED")
    dialogue.intake(tenant, row, auto=False)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    with httpx.Client(base_url=base, trust_env=False, headers={"Origin": base, "X-NDR": "1"}) as browser:
        with server(port, browser):
            opened = (
                browser.post("/api/demo/session", json={"reason": row["reason_code"]})
                .raise_for_status()
                .json()
            )
            browser.headers["X-Case"] = opened["id"]
            decision = {"text": "return my order", "request_id": str(uuid4()), "version": opened["version"]}
            proposal = browser.post("/api/chat/messages", json=decision).raise_for_status().json()
            assert proposal["state"] == "confirm"
        with server(port, browser):
            restored = browser.get("/api/chat").raise_for_status().json()
            assert restored["messages"] == proposal["messages"]
            assert restored["proposal"] == proposal["proposal"]
            repeated = browser.post("/api/chat/messages", json=decision).raise_for_status().json()
            assert repeated["version"] == proposal["version"]
            assert desk.detail(tenant, opened["id"], "operator")["operations"] == []

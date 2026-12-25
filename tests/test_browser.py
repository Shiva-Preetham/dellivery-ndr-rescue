"""Opt-in Chromium tests use the real web stack and PostgreSQL with isolated transport fixtures."""

import os
import socket
import time
from threading import Thread
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import sync_playwright, expect

from app import dialogue, desk, tms
from app.config import settings
from app.main import app, limits

from .fake import Sandbox

pytestmark = [
    pytest.mark.browser,
    pytest.mark.skipif(os.getenv("RUN_BROWSER") != "1", reason="browser disabled"),
]


@pytest.fixture
def browser(monkeypatch):
    limits.clear()
    sandbox = Sandbox(monkeypatch)
    tenant = desk.demo()
    for index, reason in enumerate(tms.REASONS):
        row = sandbox.add(tenant, f"sample-{index:04d}", reason)
        dialogue.intake(tenant, row, auto=False)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        monkeypatch.setattr(settings, "public_origin", origin)
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as driver:
                instance = driver.chromium.launch(channel=os.getenv("CHROME_CHANNEL") or None)
                yield instance, origin, sandbox
                instance.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)


def shot(page, name):
    if os.getenv("SAVE_SHOTS") == "1":
        Path("artifacts").mkdir(exist_ok=True)
        page.screenshot(path=f"artifacts/{name}.png", full_page=True)


def test_picker(browser):
    instance, origin, sandbox = browser
    page = instance.new_page(viewport={"width": 1366, "height": 820})
    page.goto(origin)
    expect(page.locator("#scenarios button")).to_have_count(5)
    shot(page, "launcher")
    page.select_option("#locale", "te")
    page.click("#launch")
    expect(page.locator("#log")).to_contain_text("డెలివరీ")
    page.set_viewport_size({"width": 390, "height": 810})
    page.click("#slots")
    expect(page.locator("#choices")).to_contain_text("ఉదయం")
    shot(page, "picker")
    page.locator("#choices button").first.click()
    expect(page.locator("#actions")).to_contain_text("నిర్ధారించు")
    assert not sandbox.calls
    page.reload()
    expect(page.locator("#actions")).to_contain_text("నిర్ధారించు")
    shot(page, "confirmation")
    page.locator("#actions button").first.click()
    expect(page.locator("#status")).to_contain_text("నవీకరించబడింది")
    assert len(sandbox.calls) == 1
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    page.click("#stop")
    expect(page.locator("#status")).to_contain_text("ఆపబడ్డాయి")
    assert sandbox.calls[-1][1] == "opt-out"

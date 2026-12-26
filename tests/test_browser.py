"""Opt-in Chromium tests use the real web stack and PostgreSQL with isolated transport fixtures."""

import os
import socket
import time
from pathlib import Path
from threading import Thread

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app import desk, dialogue, tms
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


def test_handoff(browser):
    instance, origin, sandbox = browser
    chat = instance.new_page()
    chat.goto(origin)
    chat.select_option("#locale", "en")
    chat.click("#launch")
    chat.fill("#text", "Can I get a refund?")
    chat.press("#text", "Enter")
    expect(chat.locator("#log")).to_contain_text("can't offer")
    chat.click("#help")
    expect(chat.locator("#status")).to_contain_text("Waiting")
    ops = instance.new_page(viewport={"width": 1440, "height": 940})
    ops.goto(origin + "/ops")
    ops.fill("#password", settings.ops_password.get_secret_value())
    ops.click("#login button")
    expect(ops.locator("#list .case")).to_have_count(5)
    clock = ops.locator("[data-due]").first
    before = clock.text_content()
    expect(clock).not_to_have_text(before)
    ops.locator(".case").filter(has_text="0000").click()
    ops.get_by_text("Take over").click()
    expect(ops.locator(".controls select")).to_be_visible()
    ops.select_option(".controls select", "slot")
    ops.get_by_text("Send reply").click()
    expect(chat.locator(".operator")).to_contain_text("Morning", timeout=9000)
    expect(ops.locator("#detail")).to_contain_text("Morning")
    shot(ops, "operations")
    ops.select_option("select[name=state]", "human")
    ops.click("#filters button")
    expect(ops.locator("#list .case")).to_have_count(1)
    assert not sandbox.calls
    ops.click("#logout")
    expect(ops.locator("#login")).to_be_visible()


def test_language_switch_preserves_draft(browser):
    instance, origin, sandbox = browser
    page = instance.new_page(viewport={"width": 1280, "height": 800})
    page.goto(origin)
    page.click("#launch")
    page.click("#slots")
    page.locator("#choices button").first.click()
    expect(page.locator("#actions")).to_contain_text("Confirm")
    for language, label in [
        ("hi", "सुबह"),
        ("hinglish", "Subah"),
        ("ta", "காலை"),
        ("te", "ఉదయం"),
        ("en", "Morning"),
    ]:
        page.select_option("#locale", language)
        expect(page.locator("#actions strong")).to_contain_text(label.lower())
        page.click("#slots")
        expect(page.locator("#choices")).to_contain_text(label)
        page.locator("#picker form button").click()
    assert not sandbox.calls


def test_scenario_matrix(browser):
    from app import policy

    instance, origin, sandbox = browser
    page = instance.new_page(viewport={"width": 1024, "height": 800})
    page.set_default_timeout(6000)
    page.goto(origin)
    day = next(d["date"] for d in policy.slots()[1:] if d["slots"])
    samples = [
        ("en", day + " morning", "reattempt"),
        ("hi", "Flat 14, Park Street, near tower, 560038", "address"),
        ("hinglish", "wapas", "rto"),
        ("ta", day + " மாலை", "reattempt"),
        ("te", "ఆన్‌లైన్", "payment-mode"),
    ]
    for i, (locale, message, action) in enumerate(samples):
        if i:
            page.select_option("#locale", locale)
            expect(page.locator("#identity")).to_contain_text(
                ["English", "हिन्दी", "Hinglish", "தமிழ்", "తెలుగు"][i]
            )
        else:
            page.select_option("#locale", "en")
        page.locator("#scenarios button").nth(i).click()
        page.click("#newCase" if i else "#launch")
        expect(page.locator("#identity")).to_contain_text(f"{i:04d}")
        page.fill("#text", message)
        page.press("#text", "Enter")
        expect(page.locator("#actions strong")).to_be_visible()
        assert len(sandbox.calls) == i
        page.locator("#actions button").first.click()
        expect(page.locator("#composer")).to_be_hidden()
        result = page.request.get(origin + "/api/chat").json()
        assert result["state"] == "resolved" and result["outcome"] == action
        assert len(sandbox.calls) == i + 1
        assert sandbox.calls[-1][:2] == (f"sample-{i:04d}", action)


def test_browser_tms_outage(browser, monkeypatch):
    from app import tms

    instance, origin, _ = browser
    attempts = []

    def offline(*args):
        attempts.append(args[-1])
        raise tms.Problem("TMS_500")

    monkeypatch.setattr(tms, "write", offline)
    page = instance.new_page(viewport={"width": 390, "height": 820})
    page.set_default_timeout(7500)
    page.goto(origin)
    page.select_option("#locale", "te")
    page.click("#launch")
    page.click("#slots")
    page.locator("#choices button").last.click()
    page.locator("#actions button").first.click()
    expect(page.locator("#status")).to_contain_text("పరిశీలనలో ఉంది")
    expect(page.locator("#notice")).to_be_hidden()
    expect(page.locator("#actions button")).to_have_count(0)
    page.reload()
    expect(page.locator("#status")).to_contain_text("పరిశీలనలో ఉంది")
    expect(page.locator("#stop")).to_be_visible()
    assert len(attempts) == 3 and len(set(attempts)) == 1
    shot(page, "outage-te")

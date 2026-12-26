"""Exercise the deployed simulator and operator boundaries without submitting a shipment change.

Pass the exact reviewed HTTPS origin. The --exercise flag consumes one synthetic case,
creates a draft, requests support and sends one approved operator response.
"""

import argparse
import os
from getpass import getpass
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


def expect(response, status=200):
    if response.status_code != status:
        raise RuntimeError(f"Expected HTTP {status}, got {response.status_code}")
    return response


def check(origin, exercise):
    url = urlsplit(origin)
    if url.scheme != "https" or not url.hostname or url.username or origin != "https://" + url.netloc:
        raise ValueError("Use the exact trusted HTTPS origin")
    headers = {"Origin": origin, "X-NDR": "1"}
    opts = {
        "base_url": origin,
        "headers": headers,
        "follow_redirects": False,
        "timeout": 90,
        "trust_env": False,
    }
    with httpx.Client(**opts) as chat, httpx.Client(**opts) as ops:
        for path, marker in [
            ("/health/live", '"live":true'),
            ("/health/ready", '"ready":true'),
            ("/chat", "Dellivery Assist"),
            ("/ops", "Desk sign in"),
            ("/static/chat.js", "scenarios"),
        ]:
            r = expect(chat.get(path))
            if marker not in r.text or "no-store" not in r.headers.get("cache-control", ""):
                raise RuntimeError(f"Invalid response from {path}")
            print(path, "OK")
        expect(chat.get("/api/ops/cases"), 401)
        expect(chat.get("/api/chat"), 401)
        expect(chat.post("/api/eval/conversations", json={}), 422)
        expect(chat.post("/api/eval/conversations/invalid/messages", json={"text": "hello"}), 404)
        print("Isolated routes and evaluation error contracts OK")
        if not exercise:
            return
        password = os.getenv("LIVE_OPS_PASSWORD") or getpass("Dedicated operator credential: ")
        login = expect(ops.post("/api/ops/session", json={"password": password}))
        if "secure" not in login.headers.get("set-cookie", "").lower():
            raise RuntimeError("Missing secure operator cookie")
        try:
            state = expect(
                chat.post("/api/demo/session", json={"reason": "FUTURE_DELIVERY_REQUESTED", "locale": "te"})
            ).json()
            chat.headers["X-Case"] = state["id"]
            calendar = expect(chat.get("/api/chat/slots")).json()
            day = next(day for day in reversed(calendar["days"]) if day["slots"])
            body = {
                "date": day["date"],
                "slot": day["slots"][-1],
                "policy_version": calendar["policy_version"],
                "request_id": str(uuid4()),
                "version": state["version"],
            }
            proposal = expect(chat.post("/api/chat/selection", json=body)).json()
            repeat = expect(chat.post("/api/chat/selection", json=body)).json()
            if (
                proposal["version"] != repeat["version"]
                or proposal["state"] != "confirm"
                or proposal["language"] != "te"
            ):
                raise RuntimeError("Proposal identity or language changed")
            print("Telugu picker and request replay OK")
            handoff = expect(
                chat.post(
                    "/api/chat/help", json={"request_id": str(uuid4()), "version": proposal["version"]}
                )
            ).json()
            path = "/api/ops/cases/" + state["id"]
            expect(chat.get(path), 401)
            case = expect(ops.get(path)).json()
            if handoff["state"] != "waiting" or case["operations"]:
                raise RuntimeError("Unexpected handoff state")
            owned = expect(ops.post(path + "/claim", json={"version": case["version"]})).json()
            sent = expect(
                ops.post(path + "/reply", json={"version": owned["version"], "reply": "slot"})
            ).json()
            latest = expect(chat.get("/api/chat")).json()["messages"][-1]
            if latest["role"] != "operator" or latest["text"] != sent["replies"]["slot"]:
                raise RuntimeError("Operator message did not match")
            expect(ops.post(path + "/release", json={"version": sent["version"]}))
            print("Separate customer and operator sessions, timeline, claim, reply and release OK")
            metrics = expect(ops.get("/api/ops/metrics")).json()
            print("Shipments:", metrics["total"], "Handovers:", metrics["handoffs"])
        finally:
            expect(ops.delete("/api/ops/session"))
        expect(ops.get("/api/ops/metrics"), 401)
        print("Session revocation OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--exercise", action="store_true")
    args = parser.parse_args()
    check(args.origin, args.exercise)

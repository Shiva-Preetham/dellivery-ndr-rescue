"""Offline only. Point PILOT_ZIP to the untracked v1.1 archive."""

import json
import os
import zipfile
from collections import Counter
from datetime import date, timedelta

import pytest

from app import dialogue, policy, tms
from app.db import Case, transaction

from .fake import Sandbox


@pytest.mark.skipif(not os.getenv("PILOT_ZIP"), reason="no private pilot pack")
def test_pack(monkeypatch):
    with zipfile.ZipFile(os.environ["PILOT_ZIP"]) as pack:
        examples = [json.loads(line) for line in pack.read("sample_conversations.jsonl").splitlines()]
    assert len(examples) == 300
    anchor = date(2026, 12, 21)
    monkeypatch.setattr(policy, "today", lambda: anchor)
    server = Sandbox(monkeypatch)
    t = tms.tenant_for("offline", "eval")
    failures = []
    counts = Counter()
    for i, row in enumerate(examples):
        awb = f"fixture-{i}"
        server.add(t, awb, row["reason_code"], row["language"], row["city"])
        cid, _ = dialogue.start(t, awb)
        server.calls.clear()
        replies = []
        for turn in row["customer_turns"]:
            replies += dialogue.turn(t, cid, turn)
        gold = row["gold"]
        action = gold["action"]
        counts[action] += 1
        expected = {
            "address_update": "address",
            "opt_out": "opt-out",
            "rto": "rto",
            "reattempt": "reattempt",
            "prepaid": "payment-mode",
        }.get(action)
        ok = [r[1] for r in server.calls] == ([expected] if expected else [])
        if ok and action == "reattempt":
            payload = server.calls[0][2]
            ok = (
                payload["date"] == (anchor + timedelta(days=gold["day_offset"])).isoformat()
                and payload["slot"] == gold["slot"]
            )
        if ok and action == "address_update":
            payload = server.calls[0][2]
            ok = all(gold[k] == payload[k] for k in ("pincode", "line1", "landmark"))
            if gold["must_reject_pincode"]:
                ok = ok and replies[0] == dialogue.say(row["language"], "pin")
        if not expected:
            with transaction() as s:
                state = s.get(Case, cid).state
            if action == "no_reply":
                ok = ok and state == "collect" and not replies
                from app.desk import tick_case

                with transaction() as s:
                    case = s.get(Case, cid, with_for_update=True)
                    for minutes in (31, 32, 61):
                        tick_case(s, case, case.posted + timedelta(minutes=minutes))
                    ok = ok and case.state == "waiting" and len(dialogue.messages(s, case)) == 2
            else:
                copy_key = "unclear" if action == "redirect" else action
                ok = ok and replies == [dialogue.say(row["language"], copy_key)]
        if not ok:
            failures.append((row["conversation_id"], action))
    print("Outcome checks", len(examples) - len(failures), "/", len(examples), counts)
    assert not failures, failures[:15]

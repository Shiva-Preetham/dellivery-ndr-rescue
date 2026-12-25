from copy import deepcopy

from app import operations, tms
from app.db import now


class Sandbox:
    def __init__(self, monkeypatch):
        self.rows = {}
        self.snapshots = {}
        self.calls = []
        self.keys = {}
        for name in ["ndr", "shipment", "write", "serviceable"]:
            monkeypatch.setattr(tms, name, getattr(self, name))

    def add(self, t, awb, reason, lang="en", city="Pune"):
        r = {
            "ndr_id": "case-" + awb,
            "awb": awb,
            "customer": {"preferred_language": lang, "phone": "private" + awb},
            "reason_code": reason,
            "address": {"city": city},
            "brand": "Studio",
            "attempted_at": now().isoformat(),
            "status": "open",
        }
        self.rows[t, awb] = r
        self.snapshots[t, awb] = {
            "awb": awb,
            "status": "NDR",
            "opted_out": False,
            "payment_mode": "COD",
            "timeline": [],
        }
        return r

    def ndr(self, t, awb):
        if (t, awb) not in self.rows:
            raise tms.Problem("NO_NDR", 404)
        return self.rows[t, awb]

    def shipment(self, t, awb, urgent=False):
        return deepcopy(self.snapshots[t, awb])

    def serviceable(self, t, pin):
        return len(pin) == 6 and pin != "000000"

    def write(self, t, awb, action, payload, key):
        self.calls.append((awb, action, payload, key))
        if (t, key) in self.keys:
            return self.keys[t, key]
        row = self.snapshots[t, awb]
        row["timeline"].append({"event": operations.EVENTS[action]})
        if action == "reattempt":
            row.update(status="REATTEMPT_SCHEDULED", next_attempt={k: payload[k] for k in ("date", "slot")})
        elif action == "address":
            row["address"] = payload
        elif action == "payment-mode":
            row["payment_mode"] = "PREPAID_PENDING"
        elif action == "rto":
            row["status"] = "RTO_CONFIRMED"
        elif action == "opt-out":
            row["opted_out"] = True
        self.keys[t, key] = deepcopy(row)
        return row

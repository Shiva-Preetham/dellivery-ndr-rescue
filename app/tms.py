"""Fixed-origin TMS adapter. Only the ledger is allowed to retry a mutation."""

import random
import re
import time
from datetime import timedelta
from email.utils import parsedate_to_datetime

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from .config import digest, reveal, seal
from .db import Reservation, Tenant, now, transaction

BASE = "https://d2fx6o52qv8n2b.cloudfront.net/v1/"
REASONS = (
    "CUSTOMER_NOT_REACHABLE",
    "ADDRESS_ISSUE",
    "CUSTOMER_REFUSED",
    "FUTURE_DELIVERY_REQUESTED",
    "COD_NOT_READY",
)
ACTIONS = ("reattempt", "address", "payment-mode", "rto", "opt-out")
client = httpx.Client(
    base_url=BASE, timeout=httpx.Timeout(5, connect=2), follow_redirects=False, trust_env=False
)


class Problem(Exception):
    def __init__(self, code, status=503, wait=0):
        self.code, self.status, self.wait = code, status, wait
        super().__init__(code)


def tenant_for(key, purpose):
    if not re.fullmatch(r"[!-~]{1,512}", key):
        raise Problem("INVALID_KEY", 401)
    ref = digest("key", key)
    with transaction() as s:
        s.execute(
            insert(Tenant)
            .values(key_ref=ref, credential=seal(key), purpose=purpose)
            .on_conflict_do_nothing()
        )
        tenant = s.scalar(select(Tenant).where(Tenant.key_ref == ref))
        if tenant.purpose != purpose:
            raise Problem("TENANT_SCOPE", 403)
        return tenant.id


def reserve(tenant, priority):
    with transaction() as s:
        t = s.get(Tenant, tenant, with_for_update=True)
        stamp = now()
        if not t:
            raise Problem("UNKNOWN_TENANT", 404)
        if t.pause_until and t.pause_until > stamp:
            raise Problem("RATE_LIMIT", 429, int((t.pause_until - stamp).total_seconds()) + 1)
        s.execute(
            delete(Reservation).where(
                Reservation.tenant == tenant, Reservation.created <= stamp - timedelta(seconds=60)
            )
        )
        count, oldest = s.execute(
            select(func.count(), func.min(Reservation.created)).where(Reservation.tenant == tenant)
        ).one()
        if count >= {"scan": 20, "normal": 26, "urgent": 30}[priority]:
            raise Problem("RATE_LIMIT", 429, max(1, 61 - int((stamp - oldest).total_seconds())))
        s.add(Reservation(tenant=tenant, created=stamp))
        return reveal(t.credential)


def retry_seconds(value):
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        try:
            return max(1, int((parsedate_to_datetime(value) - now()).total_seconds()) + 1)
        except (TypeError, ValueError, OverflowError):
            return 60


def request(tenant, path, *, body=None, key=None, params=None, priority="normal"):
    write = body is not None
    for i in range(1 if write else 3):
        headers = {"Authorization": "Bearer " + reserve(tenant, priority)}
        if write:
            if not key:
                raise ValueError("A persisted operation identity is required")
            headers["Idempotency-Key"] = key
        try:
            resp = client.request(
                "POST" if write else "GET", path, headers=headers, json=body, params=params
            )
        except httpx.TransportError:
            if write or i == 2:
                raise Problem("TMS_UNREACHABLE") from None
        else:
            if resp.status_code == 429:
                delay = retry_seconds(resp.headers.get("retry-after"))
                with transaction() as s:
                    t = s.get(Tenant, tenant, with_for_update=True)
                    t.pause_until = max(
                        t.pause_until or now(), now() + timedelta(seconds=min(delay, 86400))
                    )
                raise Problem("RATE_LIMIT", 429, delay)
            if resp.is_success:
                try:
                    result = resp.json()
                    if isinstance(result, dict):
                        return result
                except ValueError:
                    pass
                raise Problem("MALFORMED_TMS")
            if resp.status_code in (400, 401, 403, 404, 409, 422):
                raise Problem("TMS_" + str(resp.status_code), resp.status_code)
            if 500 <= resp.status_code < 600 and (write or i == 2):
                # Keep the origin status for the ledger, never the upstream response body.
                raise Problem(f"TMS_{resp.status_code}")
            if write or i == 2 or resp.status_code < 500:
                raise Problem("TMS_UNCERTAIN")
        time.sleep(random.uniform(0, 0.25 * 2**i))
    raise Problem("TMS_UNREACHABLE")


def check_awb(awb):
    if not isinstance(awb, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", awb):
        raise Problem("INVALID_AWB", 422)


def page(tenant, number=1, status="open"):
    if type(number) is not int or number < 1 or status not in ("open", "closed"):
        raise Problem("INVALID_PAGE", 422)
    data = request(
        tenant, "ndr", params={"status": status, "page": number, "per_page": 50}, priority="scan"
    )
    nxt = data.get("next_page")
    if (
        not isinstance(data.get("data"), list)
        or "next_page" not in data
        or (nxt is not None and (type(nxt) != int or nxt <= number))
    ):
        raise Problem("INVALID_PAGE")
    return data["data"], nxt


def ndr(tenant, awb):
    check_awb(awb)
    rows = request(tenant, "ndr", params={"awb": awb}).get("data")
    if not rows:
        raise Problem("NO_NDR", 404)
    if (
        not isinstance(rows, list)
        or len(rows) != 1
        or not isinstance(rows[0], dict)
        or rows[0].get("awb") != awb
    ):
        raise Problem("AMBIGUOUS_NDR", 409)
    return rows[0]


def shipment(tenant, awb, urgent=False):
    check_awb(awb)
    result = request(tenant, "shipments/" + awb, priority="urgent" if urgent else "normal")
    if (
        result.get("awb") != awb
        or not isinstance(result.get("status"), str)
        or not isinstance(result.get("timeline"), list)
        or any(not isinstance(e, dict) or not isinstance(e.get("event"), str) for e in result["timeline"])
        or (result.get("address") is not None and not isinstance(result["address"], dict))
        or not isinstance(result.get("opted_out"), bool)
    ):
        raise Problem("INCOMPLETE_SHIPMENT")
    return result


def serviceable(tenant, pin):
    if not re.fullmatch(r"[1-9][0-9]{5}", pin):
        return False
    r = request(tenant, "pincodes/" + pin)
    return str(r.get("pincode")) == pin and r.get("valid") is True and r.get("serviceable") is True


def write(tenant, awb, action, payload, key):
    check_awb(awb)
    if action not in ACTIONS:
        raise ValueError("Unsupported operation")
    return request(
        tenant,
        f"shipments/{awb}/{action}",
        body=payload,
        key=key,
        priority="urgent" if action == "opt-out" else "normal",
    )

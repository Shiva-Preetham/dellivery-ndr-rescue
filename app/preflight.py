"""Release checks. Never send a TMS mutation or print credentials, addresses or IDs."""

import argparse
import sys

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import select

from . import desk, tms
from .config import reveal, settings
from .db import Tenant, engine, transaction


def checks(local=False):
    if not local:
        if not settings.secure_cookies or not settings.public_origin.startswith("https://"):
            raise tms.Problem("PUBLIC_HTTPS_REQUIRED")
        if not settings.eval_enabled or not settings.jobs_enabled:
            raise tms.Problem("ENABLE_GRADING_AND_JOBS")
    print("Configuration checked", "local" if local else "public")
    expected = ScriptDirectory.from_config(Config("alembic.ini")).get_heads()
    with engine.connect() as conn:
        found = MigrationContext.configure(conn).get_current_heads()
        if not expected or set(found) != set(expected):
            raise tms.Problem("MIGRATION_REQUIRED")
    # A wrong DATA_KEY could otherwise silently create a second tenant for one key.
    with transaction() as session:
        credential = session.scalar(select(Tenant.credential).limit(1))
        if credential:
            reveal(credential)
    print("Migration heads match. Existing credential checked if present.")
    tenant = desk.demo()
    rows, _ = tms.page(tenant)
    if not rows or not isinstance(rows[0], dict):
        raise tms.Problem("NO_DEMO_NDR")
    awb = rows[0].get("awb")
    tms.check_awb(awb)
    ndr = tms.ndr(tenant, awb)
    shipment = tms.shipment(tenant, awb)
    if ndr.get("ndr_id") != rows[0].get("ndr_id") or shipment["awb"] != awb:
        raise tms.Problem("INCONSISTENT_TMS")
    print("TMS feed, exact NDR and shipment reads agree. Write availability untested.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local", action="store_true", help="Allow a local HTTP origin and disabled release flags"
    )
    try:
        checks(parser.parse_args().local)
    except tms.Problem as exc:
        print("Check failed", exc.code, file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - diagnostics must exclude connection strings and decrypted values
        print("Check failed", type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

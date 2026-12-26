"""Single-replica startup for hosts without a separate release-command phase."""

import os
import sys

import uvicorn
from alembic import command
from alembic.config import Config


def start():
    if os.environ.get("MIGRATE_ON_START", "").lower() == "true":
        try:
            command.upgrade(Config("alembic.ini"), "head")
        except Exception as exc:  # noqa: BLE001 - startup diagnostics must exclude credentials
            print("Schema upgrade failed", type(exc).__name__, file=sys.stderr)
            return 1
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        workers=1,
        access_log=False,
        proxy_headers=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(start())

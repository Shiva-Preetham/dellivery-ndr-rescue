import os
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

values = dotenv_values(Path(".env"))
test_url = os.getenv("TEST_DATABASE_URL") or values.get("TEST_DATABASE_URL")
if (
    not test_url
    or not make_url(test_url).database.endswith("_test")
    or make_url(test_url).host not in {"localhost", "127.0.0.1"}
):
    raise RuntimeError("Point TEST_DATABASE_URL at a disposable local *_test database")
os.environ.update(
    DATABASE_URL=test_url,
    DATA_KEY=Fernet.generate_key().decode(),
    OPS_PASSWORD="test-only-password-42",
    EVAL_ENABLED="true",
    JOBS_ENABLED="false",
    SECURE_COOKIES="false",
    TMS_API_KEY="demo-fixture",
    PUBLIC_ORIGIN="http://127.0.0.1:8765",
)


@pytest.fixture(scope="session", autouse=True)
def migrations():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean(migrations):
    from app.db import Base, engine
    from app.main import limits

    limits.clear()

    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())

"""Persistent workflow records. Secrets and message text use authenticated encryption."""

from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import seal, settings


def now():
    return datetime.now(UTC)


def uid():
    return str(uuid4())


def instant():
    return Column(DateTime(timezone=True))


def required(kind, **kw):
    return Column(kind, nullable=False, **kw)


class Base(DeclarativeBase):
    id = Column(String, primary_key=True, default=uid)
    created = required(DateTime(timezone=True), default=now)


class Tenant(Base):
    __tablename__ = "tenant"
    key_ref = required(String, unique=True)
    credential = required(LargeBinary)
    purpose = required(String)
    pause_until = instant()
    scan_page = required(Integer, default=1)
    scan_after = instant()


class Contact(Base):
    __tablename__ = "contact"
    tenant = required(ForeignKey("tenant.id"))
    phone_ref = required(String)
    suppressed = instant()
    __table_args__ = (UniqueConstraint("tenant", "phone_ref"), UniqueConstraint("tenant", "id"))


class Case(Base):
    """One active dialogue per NDR. Separate sources of truth for dialogue and shipment."""

    __tablename__ = "ndr_case"
    tenant = required(ForeignKey("tenant.id"))
    contact = required(String)
    ndr_ref = required(String)
    awb_ref = required(String, index=True)
    suffix = required(String)
    reason = required(String)
    brand = required(String)
    context = required(LargeBinary)
    attempted = required(DateTime(timezone=True))
    posted = instant()
    viewed = instant()
    replied = instant()
    resolved = instant()
    reminded = instant()
    escalated = instant()
    language = required(String, default="en")
    manual = required(Boolean, default=False)
    state = required(String, default="collect")
    outcome = Column(String)
    owner = Column(String)
    version = required(Integer, default=1)
    revision = required(Integer, default=0)
    draft = Column(LargeBinary)
    __table_args__ = (
        UniqueConstraint("tenant", "ndr_ref"),
        UniqueConstraint("tenant", "id"),
        UniqueConstraint("tenant", "id", "awb_ref"),
        ForeignKeyConstraint(["tenant", "contact"], ["contact.tenant", "contact.id"]),
        Index("deadline_queue", "tenant", "state", "attempted"),
        CheckConstraint("language IN ('en','hi','hinglish','ta','te')"),
    )


def same_case():
    return ForeignKeyConstraint(["tenant", "case_id"], ["ndr_case.tenant", "ndr_case.id"])


class Grant(Base):
    __tablename__ = "access_grant"
    tenant = required(ForeignKey("tenant.id"))
    case_id = Column(String)
    token_ref = required(String, unique=True)
    purpose = required(String)
    expires = required(DateTime(timezone=True))
    __table_args__ = (same_case(), CheckConstraint("(purpose='ops') = (case_id IS NULL)"))


class Entry(Base):
    """Conversation and timeline share an ordered, append-only stream."""

    __tablename__ = "entry"
    tenant = required(String)
    case_id = required(String)
    seq = required(Integer)
    kind = required(String)
    role = required(String)
    body = required(LargeBinary)
    ref = Column(String)
    __table_args__ = (same_case(), UniqueConstraint("case_id", "seq"), UniqueConstraint("case_id", "ref"))


class Operation(Base):
    __tablename__ = "operation"
    tenant = required(String)
    case_id = required(String)
    awb_ref = required(String)
    revision = required(Integer)
    action = required(String)
    fingerprint = required(String)
    payload = required(LargeBinary)
    baseline = Column(LargeBinary)
    remote_key = required(String, unique=True, default=uid)
    state = required(String, default="PENDING")
    lease = instant()
    generation = required(Integer, default=0)
    verified = instant()
    error = Column(String)
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant", "case_id", "awb_ref"], ["ndr_case.tenant", "ndr_case.id", "ndr_case.awb_ref"]
        ),
        UniqueConstraint("case_id", "revision", "action"),
        Index(
            "one_unresolved",
            "tenant",
            "awb_ref",
            unique=True,
            postgresql_where=text(
                "action <> 'opt-out' AND state IN ('PENDING','EXECUTING','UNKNOWN','REVIEW')"
            ),
        ),
        Index("one_stop", "tenant", "awb_ref", unique=True, postgresql_where=text("action='opt-out'")),
        CheckConstraint(
            "state IN ('PENDING','EXECUTING','UNKNOWN','REVIEW','SUCCEEDED','FAILED','CANCELLED')"
        ),
    )


@event.listens_for(Operation, "before_update")
def immutable_intent(mapper, connection, target):
    for field in (
        "tenant",
        "case_id",
        "awb_ref",
        "revision",
        "action",
        "fingerprint",
        "payload",
        "remote_key",
    ):
        if inspect(target).attrs[field].history.has_changes():
            raise ValueError("Operation intent cannot change")


class Attempt(Base):
    __tablename__ = "attempt"
    operation = required(ForeignKey("operation.id"), index=True)
    phase = required(String)
    result = required(String)
    generation = required(Integer)


class Reservation(Base):
    __tablename__ = "reservation"
    tenant = required(ForeignKey("tenant.id"))
    __table_args__ = (Index("quota_window", "tenant", "created"),)


url = settings.database_url.get_secret_value()
for scheme in ("postgres://", "postgresql://"):
    if url.startswith(scheme):
        url = "postgresql+psycopg://" + url.removeprefix(scheme)
engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
Session = sessionmaker(engine, expire_on_commit=False)


@contextmanager
def transaction():
    with Session.begin() as session:
        yield session


def audit(s, c, kind, body="", role="system", ref=None):
    # Call only while owning the case row, including on initial insert.
    c.version += 1
    e = Entry(tenant=c.tenant, case_id=c.id, seq=c.version, kind=kind, role=role, body=seal(body), ref=ref)
    s.add(e)
    return e

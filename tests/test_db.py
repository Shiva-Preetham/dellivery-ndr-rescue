import pytest
from sqlalchemy.exc import IntegrityError

from app.config import digest, reveal, seal
from app.db import Case, Contact, Entry, Operation, Tenant, audit, now, transaction


def test_storage_and_constraints():
    with transaction() as s:
        t = Tenant(key_ref=digest("tenant", "abc"), credential=seal("private"), purpose="eval")
        s.add(t)
        s.flush()
        p = Contact(tenant=t.id, phone_ref="opaque")
        s.add(p)
        s.flush()
        c = Case(
            tenant=t.id,
            contact=p.id,
            ndr_ref="a",
            awb_ref="b",
            suffix="last",
            reason="sample",
            brand="test",
            context=seal({}),
            attempted=now(),
        )
        s.add(c)
        s.flush()
        audit(s, c, "inbound", "sensitive text")

        def booking(rev):
            return Operation(
                tenant=t.id,
                case_id=c.id,
                awb_ref=c.awb_ref,
                revision=rev,
                action="reattempt",
                fingerprint="f",
                payload=seal({}),
            )

        op = booking(1)
        s.add(op)
    with transaction() as s:
        entry = s.query(Entry).one()
        assert b"sensitive" not in entry.body and reveal(entry.body) == "sensitive text"
    with pytest.raises(IntegrityError), transaction() as s:
        s.add(booking(2))
    with pytest.raises(ValueError), transaction() as s:
        s.get(Operation, op.id).payload = seal({"changed": True})
    with transaction() as s:
        assert reveal(s.get(Operation, op.id).payload) == {}

from datetime import date

from app.policy import address, allowed, calendar, control, slots


def test_days():
    base = date(2026, 12, 25)
    assert calendar("day after tomorrow afternoon", base) == {"date": "2026-12-27", "slot": "afternoon"}
    assert not allowed(date(2026, 12, 27), base)
    assert slots(base)[2]["slots"] == []
    assert allowed(date(2026, 12, 28), base)
    assert not allowed(date(2026, 12, 29), base)
    assert calendar("రేపు ఉదయం", base) == calendar("kal subah", base) == calendar("நாளை காலை", base)
    assert calendar("tomorrow morning or evening", base)["slot"] == "invalid"


def test_specific_control():
    assert control("STOP") == "stop"
    assert control("stop bhejna band karo") == "stop"
    assert control("useless idiots, stop wasting my time") == "close_politely"
    assert control("yes, but change tomorrow") is None
    assert control("అవును") == "yes"
    assert control("இதற்கு தள்ளுபடி வேண்டும்") == "no_promise"


def test_address():
    assert address("Flat 8, Park, near Library, PIN 41102") == {
        "line1": "Flat 8, Park",
        "landmark": "Library",
        "pincode": "41102",
    }
    assert address("sorry 411021 hai") == {"pincode": "411021"}

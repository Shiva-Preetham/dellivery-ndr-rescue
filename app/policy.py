"""Business rules independent of the model, browser and wall-clock timezone."""

import re
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from .db import now

IST = ZoneInfo("Asia/Kolkata")
SLOTS = ("morning", "afternoon", "evening")
DAY2 = r"day after tomorrow|parso[n]?|परसों|நாளை மறுநாள்|எல்லை மறுநாள்|ఎల్లుండి|ellundi"
DAY1 = r"tomorrow|tmrw|tomo\b|\bkal\b|कल|நாளை|naalai|రేపు|repu"
DAY0 = r"today|\baaj\b|आज|இன்று|ఈ రోజు|ఈరోజు|ivala"
TIMES = (
    r"morning|subah|सुबह|காலை|ఉదయం|udayam|poddu",
    r"afternoon|dopahar|dupehar|दोपहर|மதியம்|మధ్యాహ్నం|madhyan",
    r"evening|shaam|sham\b|शाम|மாலை|సాయంత్రం|sayan",
)
STOP = r"^(?:please\s+)?(?:stop(?:\s+(?:bhejna band karo|messaging(?: me)?|sending messages|all|messages?))?|unsubscribe|opt[ -]?out|do not (?:contact|message|text) me|don't (?:contact|message|text) me|message mat karo|मैसेज बंद करो|संदेश बंद करें|செய்தி அனுப்பாதீர்கள்|సందేశాలు ఆపండి|మెసేజ్ చేయొద్దు|messages pampakandi)[\s.!।]*$"
NO_MONEY = r"refund|discount|free (?:delivery|shipping)|cashback|coupon|छूट|रिफंड|தள்ளுபடி|பணத்தைத் திருப்பி|డిస్కౌంట్|తగ్గింపు|రిఫండ్"
ABUSE = r"idiot|useless|go to hell|bekaar|pagal|बेकार|பயனற்ற|వెధవ"
HELP = r"\b(?:human|operator|talk to (?:a )?(?:person|agent)|customer care|support agent|insaan|agent)\b|इंसान|प्रतिनिधि|மனித|உதவியாளர்|మానవ|సిబ్బంది"
PAY = r"prepaid|online|\bupi\b|payment link|ऑनलाइन|यूपीआई|ஆன்லைன|யுபிஐ|ఆన్‌లైన్|ఆన్లైన్|యూపీఐ"
RETURN = r"\bcancel\b|\breturn (?:it|this|the order|my order)\b|don't want (?:it|this)|do not want (?:it|this)|wapas|वापस|रद्द|ரத்து|திருப்பி அனுப்ப|రద్దు|వాపస్|తిరిగి పంప|vaddu"
YES = r"yes(?:[, ]+(?:correct|please|confirm|go ahead|do it|that's correct))?|confirm(?:ed)?|correct|ok(?:ay)?|haan(?: sahi hai)?|han|हाँ(?:,? सही है)?|हां(?:,? सही है)?|ஆம்(?:,? சரி)?|சரி|అవును(?:,? సరే|,? సరైనదే)?|సరే|avunu|sare"
NO = r"no|nope|change|edit|revise|nahi|नहीं|இல்லை|కాదు|మార్చు"


def today():
    return now().astimezone(IST).date()


def allowed(day, base=None):
    base = base or today()
    return base <= day <= base + timedelta(days=3) and day.weekday() != 6


def slots(base=None):
    base = base or today()
    return [
        {"date": day.isoformat(), "slots": list(SLOTS) if allowed(day, base) else []}
        for day in [base + timedelta(days=i) for i in range(4)]
    ]


def calendar(text, base=None):
    base = base or today()
    value = text.casefold()
    days = set()
    dates = re.findall(r"\b\d{4}-\d\d-\d\d\b", value)
    try:
        days.update(date.fromisoformat(d) for d in dates)
    except ValueError:
        return {"date": "invalid"}
    for offset, pattern in [(2, DAY2), (1, DAY1), (0, DAY0)]:
        if re.search(pattern, value):
            days.add(base + timedelta(days=offset))
            value = re.sub(pattern, " ", value)
    for i, name in enumerate(
        ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    ):
        if re.search(r"\b" + name + r"\b", value):
            days.add(base + timedelta(days=(i - base.weekday()) % 7))
    found = [slot for pattern, slot in zip(TIMES, SLOTS) if re.search(pattern, value)]
    result = {}
    if days:
        result["date"] = next(iter(days)).isoformat() if len(days) == 1 else "invalid"
    if found:
        result["slot"] = found[0] if len(found) == 1 else "invalid"
    return result


def address(text):
    parts = {}
    pins = re.findall(r"(?<!\d)\d{5,7}(?!\d)", text)
    if pins:
        parts["pincode"] = pins[0] if len(pins) == 1 else ""
        text = text[: text.index(pins[0])]
    text = re.sub(r"(?i)[,\s]*(?:pin(?:code)?|पिनकोड|பின்கோடு|పిన్ కోడ్)?\s*[:,-]?\s*$", "", text)
    start = re.search(
        r"(?i)(?:flat|house(?! no is missing)|plot|apt|door|unit|#)\s*[\w/-]*\d|\b[A-Za-z]-\d|\b\d{1,4}\s*,",
        text,
    )
    if start:
        text = text[start.start() :]
    split = re.split(r"(?i)\s*\b(?:landmark|near)\b\s*[:,-]?\s*", text, maxsplit=1)
    if len(split) == 2:
        text, mark = split
        parts["landmark"] = mark.strip(" ,.")
    else:
        m = re.search(r"(?i),\s*([^,]+?)\s+(?:ke paas|के पास|அருகில்|దగ్గర|daggara)\s*$", text)
        if m:
            parts["landmark"] = m[1].strip()
            text = text[: m.start()]
    if re.search(r"\d", text) and len(text.strip()) >= 3:
        parts["line1"] = text.strip(" ,.।")
    return parts


def valid_target(action, payload):
    if action == "reattempt":
        try:
            return allowed(date.fromisoformat(payload["date"])) and payload["slot"] in SLOTS
        except (ValueError, TypeError, KeyError):
            return False
    if action == "address":
        return bool(
            all(
                isinstance(payload.get(k), str) and 0 < len(payload[k].strip()) <= 200
                for k in ("line1", "landmark", "city", "pincode")
            )
            and re.search(r"\d", payload["line1"])
            and re.fullmatch(r"[1-9][0-9]{5}", payload["pincode"])
        )
    return (action, payload) in (
        ("payment-mode", {"mode": "prepaid"}),
        ("rto", {"reason": "Customer confirmed return"}),
        ("opt-out", {}),
    )


def control(text):
    v = text.strip().casefold()
    if re.fullmatch(STOP, v) or re.search(
        r"^(?:please )?(?:stop (?:messaging|texting|contacting|sending messages)|unsubscribe|do not (?:message|contact|text) me|opt out)\b",
        v,
    ):
        return "stop"
    if re.search(NO_MONEY, v):
        return "no_promise"
    if re.search(HELP, v):
        return "help"
    if re.search(ABUSE, v):
        return "close_politely"
    v = v.strip(" .!।")
    if re.fullmatch(YES, v):
        return "yes"
    if re.fullmatch(NO, v):
        return "no"
    return None

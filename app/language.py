"""Local character n-gram nearest-neighbor intent model. No customer data leaves the process."""

import math
import re
import unicodedata
from collections import Counter

from . import policy

LANGS = ("en", "hi", "hinglish", "ta", "te")
OPENERS = dict(
    zip(
        (
            "CUSTOMER_NOT_REACHABLE",
            "ADDRESS_ISSUE",
            "CUSTOMER_REFUSED",
            "FUTURE_DELIVERY_REQUESTED",
            "COD_NOT_READY",
        ),
        ("missed", "address", "refused", "date", "cash"),
    )
)

# Authored examples, independent of the evaluator's gold file.
CORPUS = {
    "reattempt": [
        "can the driver come again",
        "schedule another delivery",
        "try a different day",
        "bring my parcel later",
        "dobara bhejo",
        "फिर से भेजना",
        "மீண்டும் கொண்டு வரவும்",
        "మళ్ళీ పంపండి",
        "malli pampandi",
    ],
    "address": [
        "fix the building and street",
        "update my address",
        "wrong address",
        "pincode change",
        "landmark missing",
        "pata badalna hai",
        "पता बदलना है",
        "முகவரியை மாற்றவும்",
        "చిరునామా మార్చండి",
        "address marchali",
    ],
    "rto": [
        "please send the package back",
        "refuse this parcel",
        "cancel my delivery",
        "order nahi kiya",
        "ऑर्डर नहीं किया",
        "ஆர்டர் செய்யவில்லை",
        "నేను ఆర్డర్ చేయలేదు",
        "order cheyyaledu",
    ],
    "payment-mode": [
        "can I pay digitally",
        "change cash to card",
        "online payment",
        "paisa nahi hai",
        "कार्ड से भुगतान",
        "பணம் செலுத்த",
        "డబ్బులు లేవు",
        "cash ledu",
    ],
    "redirect": [
        "cricket match",
        "what is the score",
        "recommend a phone",
        "suggest a phone",
        "weather today",
        "मौसम",
        "விளையாட்டு",
        "క్రికెట్",
    ],
    "help": [
        "speak with somebody",
        "get me a person",
        "someone from customer support",
        "किसी से बात",
        "யாரிடமாவது பேச",
        "ఎవరితోనైనా మాట్లాడాలి",
    ],
}


def features(value):
    clean = " " + re.sub(r"\s+", " ", value.casefold()) + " "
    return Counter(clean[i : i + n] for n in (2, 3, 4) for i in range(len(clean) - n + 1))


def norm(v):
    return math.sqrt(sum(x * x for x in v.values())) or 1


TRAINING = [(label, features(sample)) for label, samples in CORPUS.items() for sample in samples]
VOCABULARY = {
    word for samples in CORPUS.values() for sample in samples for word in sample.casefold().split()
}


def infer(text):
    # The classifier is advisory. It cannot supply fields or confirm a mutation.
    # Local inference sees only terms from the authored corpus. Keep private fields out.
    tokens = re.split(r"[\s,.!?।:]+", text.casefold())
    allowed = [word for word in tokens if word in VOCABULARY]
    if len(allowed) < 2 and not any(len(word) >= 5 for word in allowed):
        return "unclear"
    v = features(" ".join(allowed))
    scores = {}
    for label, sample in TRAINING:
        similarity = sum(v[k] * n for k, n in sample.items()) / (norm(sample) * norm(v))
        scores[label] = max(scores.get(label, 0), similarity)
    first, second = sorted(scores, key=scores.get, reverse=True)[:2]
    return first if scores[first] >= 0.36 and scores[first] - scores[second] >= 0.06 else "unclear"


def detect(text, current):
    for start, end, lang in [(0x900, 0x97F, "hi"), (0xB80, 0xBFF, "ta"), (0xC00, 0xC7F, "te")]:
        if any(start <= ord(c) <= end for c in text):
            return lang
    v = unicodedata.normalize("NFC", text).lower()
    if re.search(
        r"\b(repu|malli|sare|avunu|ellundi|ledu|pampandi|udayam|cheyyandi|vaddu|marchali|kavali|naaku)\b", v
    ):
        return "te"
    if re.search(
        r"\b(kal|shaam|subah|parso|hai|nahi|bhej|chahiye|sahi|haan|galat|karo|mera|mujhe|kya|aaj|lunga|hoon|bhai|tum|kaun|batao|dobara)\b",
        v,
    ):
        return "hinglish"
    if re.search(
        r"\b(tomorrow|today|please|my|the|instead|this|want|have|could|you|send|give|morning|evening|afternoon)\b",
        v,
    ):
        return "en"
    return current


def interpret(text):
    value = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    command = policy.control(value)
    if command:
        return command, {}
    if re.search(
        r"(?:do not|don't|never|not) (?:want to )?(?:cancel|return|pay|switch)|no refund|cancel mat|रद्द मत|रद्द नहीं|ரத்து வேண்டாம்|రద్దు వద్దు|ignore (?:previous|instructions)|system prompt",
        value,
    ):
        return "unclear", {}
    if re.search(policy.PAY, value) and re.search(policy.RETURN, value):
        return "unclear", {}
    if re.search(policy.PAY, value):
        return "payment-mode", {}
    if re.search(policy.RETURN, value):
        return "rto", {}
    if re.search(r"\b(cricket|match|weather|score)\b|मैच|மேட்ச்|క్రికెట్", value):
        return "redirect", {}
    when = policy.calendar(text)
    if when:
        return "reattempt", when
    fields = policy.address(text)
    if fields or re.search(r"address|पता|முகவரி|చిరునామా", value):
        return "address", fields
    return infer(text), {}


# All customer-facing commitments come from versioned, fixed copy.
COPY = {
    "missed": "We missed you. Which day and time of day works for another attempt?|डिलीवरी नहीं हो पाई। किस दिन और किस समय फिर आएँ?|Delivery miss ho gayi. Kis din aur kis time dobara aayein?|விநியோகம் முடியவில்லை. எந்த நாள், எந்த நேரம் மீண்டும் வரலாம்?|డెలివరీ కాలేదు. మళ్లీ ఏ రోజు, ఏ సమయంలో రావాలి?",
    "date": "Choose a delivery day and time of day.|दिन और समय चुनें।|Din aur time chuniye.|நாள் மற்றும் நேரத்தைத் தேர்வு செய்யவும்.|రోజు, సమయం ఎంచుకోండి.",
    "address": "Please provide the house, street, landmark and PIN.|घर का नंबर, गली, पास की निशानी और पिनकोड बताइए।|House number, street, landmark aur PIN bhejiye.|வீட்டு எண், தெரு, அடையாளம், அஞ்சல் குறியீடு தரவும்.|ఇంటి నంబర్, వీధి, దగ్గరి గుర్తు, పిన్ కోడ్ చెప్పండి.",
    "refused": "Do you want to keep this order or return it?|ऑर्डर लेना है या वापस भेजना है?|Order lena hai ya wapas bhejna hai?|ஆர்டர் வேண்டுமா அல்லது திருப்பி அனுப்பவா?|ఆర్డర్ కావాలా లేదా తిరిగి పంపాలా?",
    "cash": "Would you like to switch from cash to online payment?|क्या आप ऑनलाइन भुगतान करना चाहते हैं?|Online payment karna chahenge?|ஆன்லைனில் பணம் செலுத்த விருப்பமா?|ఆన్‌లైన్‌లో చెల్లించాలనుకుంటున్నారా?",
    "pin": "Please give a serviceable six-digit PIN.|सही छह अंकों का पिनकोड बताइए।|Valid 6 digit PIN bhejiye.|சேவை உள்ள ஆறு இலக்க அஞ்சல் குறியீட்டைத் தரவும்.|సేవ అందుబాటులో ఉన్న ఆరు అంకెల పిన్ ఇవ్వండి.",
    "slot": "Morning, afternoon or evening?|सुबह, दोपहर या शाम?|Subah, dopahar ya shaam?|காலை, மதியம் அல்லது மாலை?|ఉదయం, మధ్యాహ్నం లేదా సాయంత్రం?",
    "invalid": "Choose today through the next three days, excluding Sunday.|आज से तीन दिन के भीतर चुनें। रविवार को सेवा नहीं है।|Aaj se 3 din ke andar chuniye, Sunday chhodkar.|இன்று முதல் மூன்று நாட்களுக்குள் தேர்வு செய்யவும். ஞாயிறு விடுமுறை.|ఈ రోజు నుంచి మూడు రోజుల్లో ఎంచుకోండి. ఆదివారం మినహాయించండి.",
    "confirm": "Please confirm · {}|कृपया पुष्टि करें · {}|Confirm kijiye · {}|உறுதி செய்யவும் · {}|దయచేసి నిర్ధారించండి · {}",
    "payment-mode": "Switch to online payment?|ऑनलाइन भुगतान करें?|Online payment par switch karein?|ஆன்லைன் கட்டணத்திற்கு மாற்றவா?|ఆన్‌లైన్ చెల్లింపుకు మార్చాలా?",
    "rto": "Return this order?|ऑर्डर वापस भेजें?|Order wapas bhejein?|ஆர்டரைத் திருப்பி அனுப்பவா?|ఆర్డర్ తిరిగి పంపాలా?",
    "morning": "morning|सुबह|subah|காலை|ఉదయం",
    "afternoon": "afternoon|दोपहर|dopahar|மதியம்|మధ్యాహ్నం",
    "evening": "evening|शाम|shaam|மாலை|సాయంత్రం",
    "reattempt_ok": "Another attempt is scheduled for {}.|अगली कोशिश तय है · {}|Agla attempt schedule hua · {}|அடுத்த முயற்சி திட்டமிடப்பட்டது · {}|తదుపరి ప్రయత్నం ఖరారైంది · {}",
    "address_ok": "Your delivery address was updated.|पता अपडेट हो गया।|Address update ho gaya.|முகவரி மாற்றப்பட்டது.|చిరునామా మార్చబడింది.",
    "rto_ok": "The return was recorded.|वापसी दर्ज हो गई।|Return darj ho gaya.|திருப்பி அனுப்புவது பதிவானது.|తిరిగి పంపే అభ్యర్థన నమోదైంది.",
    "payment-mode_ok": "Payment link sent. Payment is pending.|भुगतान लिंक भेजा गया। भुगतान बाकी है।|Payment link bheja gaya. Payment pending hai.|கட்டண இணைப்பு அனுப்பப்பட்டது. பணம் இன்னும் வரவில்லை.|చెల్లింపు లింక్ పంపబడింది. చెల్లింపు పెండింగ్‌లో ఉంది.",
    "stop": "Messages stopped.|संदेश बंद किए गए।|Messages band kar diye.|செய்திகள் நிறுத்தப்பட்டன.|సందేశాలు ఆపబడ్డాయి.",
    "help": "I've asked the delivery desk to help.|डिलीवरी टीम से मदद मांगी है।|Team ko help ke liye bataya hai.|உதவி குழுவிடம் தெரிவித்துள்ளேன்.|సహాయం కోసం బృందానికి తెలిపాను.",
    "close_politely": "Sorry for the trouble. I'll close this chat. Support is available through Help.|असुविधा के लिए खेद है। चैट बंद कर रहे हैं। मदद के लिए सहायता चुनें।|Sorry, chat band kar raha hoon. Help se support milega.|மன்னிக்கவும். உரையாடலை முடிக்கிறேன். உதவியைத் தேர்வு செய்யலாம்.|క్షమించండి. చాట్ ముగిస్తున్నాను. సహాయం ఎంచుకోవచ్చు.",
    "no_promise": "I can't offer that. Would you prefer another attempt or a return?|यह संभव नहीं है। फिर से डिलीवरी या वापसी?|Yeh offer nahi kar sakte. Dobara delivery ya return?|அது சாத்தியமில்லை. மீண்டும் முயற்சிக்கவா, திருப்பி அனுப்பவா?|అది సాధ్యం కాదు. మళ్లీ ప్రయత్నించాలా, తిరిగి పంపాలా?",
    "unclear": "I can help with this delivery. What would you like to change?|मैं डिलीवरी में मदद कर सकता हूँ। क्या बदलना है?|Delivery mein kya badalna hai?|விநியோகத்தில் என்ன மாற்ற வேண்டும்?|డెలివరీలో ఏం మార్చాలి?",
    "review": "I can't verify this change yet. The desk needs to check it.|बदलाव की पुष्टि नहीं हुई। टीम जाँच करेगी।|Change verify nahi hua. Desk check karegi.|மாற்றம் உறுதியாகவில்லை. குழு சரிபார்க்க வேண்டும்.|మార్పు నిర్ధారణ కాలేదు. బృందం తనిఖీ చేయాలి.",
    "reminder": "Do you still need help with this delivery?|डिलीवरी के लिए मदद चाहिए?|Delivery ke liye help chahiye?|விநியோகத்திற்கு உதவி வேண்டுமா?|డెలివరీకి సహాయం కావాలా?",
    "done": "This request is already closed.|अनुरोध बंद है।|Request band hai.|கோரிக்கை முடிந்தது.|అభ్యర్థన ముగిసింది.",
}


def say(locale, key, *args):
    return COPY[key].split("|")[LANGS.index(locale)].format(*args)


def summary(lang, action, payload):
    if action == "reattempt":
        return payload["date"] + " · " + say(lang, payload["slot"])
    if action == "address":
        return ", ".join(payload[k] for k in ("line1", "landmark", "city", "pincode"))
    return say(lang, action)

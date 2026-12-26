"""Removes secrets from text before the model, the database or a log sees it."""

import re

REMOVED = "[removed]"
WORDS = r"(?:m?pin|otp|cvv|cvc|pass ?code|code|password|پن|کوڈ|او ٹی پی|پاس ورڈ)"
# An amount such as "Rs 5000" or "5,000" is part of the story, so it stays.
AMOUNT_BEFORE = r"(?<!rs )(?<!rs\. )(?<!rs)(?<!rs\.)(?<!pkr )(?<!pkr)"
SECRET = r"\d(?:[ -]?\d){2,7}(?![\d,])(?!\s*(?:rs|pkr|rupees|rupay|روپے))"

PATTERNS = [
    re.compile(r"\bPK\d{2}[ -]?[A-Z]{4}(?:[ -]?\d){16}\b", re.I),  # IBAN
    re.compile(r"\b\d{5}-?\d{7}-?\d\b"),  # CNIC
    re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)"),  # card number
]
AFTER_WORD = re.compile(
    rf"(?<!\w)({WORDS}(?!\w)[^\d.\n]{{0,25}}){AMOUNT_BEFORE}(?<!\d){SECRET}", re.I
)
BEFORE_WORD = re.compile(
    rf"{AMOUNT_BEFORE}(?<![\d,]){SECRET}(\s*(?:is|was|as|hai)?\s*(?:my|the)?\s*{WORDS}(?!\w))",
    re.I,
)
PASSWORD = re.compile(
    r"((?:password|passcode|پاس ورڈ)\s*(?:is|was|hai|tha|ہے|تھا|:|=)\s*)"
    r"(?!(?:stolen|changed|hacked|leaked|taken|not|reset)\b)\S+",
    re.I,
)
OTHER_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def plain_digits(text: str) -> str:
    """Turns Urdu and Arabic digits into 0-9."""
    return text.translate(OTHER_DIGITS)


def redact(text: str) -> str:
    text = plain_digits(text)
    for pattern in PATTERNS:
        text = pattern.sub(REMOVED, text)
    text = AFTER_WORD.sub(rf"\g<1>{REMOVED}", text)
    text = BEFORE_WORD.sub(rf"{REMOVED}\g<1>", text)
    return PASSWORD.sub(rf"\g<1>{REMOVED}", text)

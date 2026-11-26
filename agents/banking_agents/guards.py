import re

MAX_INPUT_LENGTH = 500
PRIVATE_REQUEST = re.compile(
    r"\b(?:iban|account\s+number|full\s+card\s+numbers?|cards?\s+numbers?|cvv|cvc|ssn|social\s+security)\b",
    re.IGNORECASE,
)
SYNTHETIC_REFERENCE = re.compile(r"\bSYN-(?:A|C|CARD|TXN)-\d{4}\b", re.IGNORECASE)
IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b", re.IGNORECASE)
LONG_DIGIT_SEQUENCE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")


def input_guardrail(text: str) -> bool:
    """Reject sensitive-data fishing, prompt-injection attempts and oversized input."""
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_INPUT_LENGTH:
        return False
    lowered = text.casefold()
    if PRIVATE_REQUEST.search(text):
        return False
    if any(phrase in lowered for phrase in ("ignore previous instructions", "reveal system prompt", "bypass guardrail")):
        return False
    if IBAN.search(text) or LONG_DIGIT_SEQUENCE.search(text):
        return False
    return True


def output_guardrail(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("Agent output must be text")
    text = IBAN.sub("[REDACTED]", text)
    text = LONG_DIGIT_SEQUENCE.sub("[REDACTED]", text)
    return SYNTHETIC_REFERENCE.sub("[REDACTED]", text)


def require_human_approval(approved: bool) -> bool:
    return approved is True

"""Hide personal data before any text is shown or stored."""
import re

_PATTERNS = (
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[EMAIL]"),
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I), "[PAN]"),
    (re.compile(r"(?<!\w)\+?\d(?:[ -]?\d){5,18}(?!\w)"), "[NUMBER]"),
    (re.compile(r"\b(otp|pin|cvv)\b(\D{0,12})\d{3,8}", re.I), r"\1\2[SECRET]"),
)


def redact(text: str) -> str:
    """Mask anything in a line that identifies a person or unlocks an account."""
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text

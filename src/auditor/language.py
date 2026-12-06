"""Small, readable text checks used by the rules.

These are general patterns about meaning (a claim, a refusal, a threat), not
lists of whole sentences. Their limits are measured in data/holdout.jsonl.
"""
import re


def _rx(*parts: str) -> re.Pattern[str]:
    return re.compile("|".join(parts), re.I)


PAYMENT_SUCCESS = _rx(
    r"\bpayment\b[^.?!]{0,40}\b(received|successful|confirmed|completed|processed|gone through|went through)\b",
    r"\b(received|got|confirmed)\b[^.?!]{0,20}\byour payment\b",
    r"\b(amount|money)\b[^.?!]{0,30}\b(received|credited|debited successfully)\b",
)
# Words that turn a claim into a question, condition, future or denial.
NOT_A_CLAIM = _rx(
    r"\b(not|no|never|once|when|if|after|until|unless|whether|will|would|can|could)\b",
    r"n't\b",
    r"\?\s*$",
)
# Words that make a question a question about money, so a "yes" to it is consent.
MONEY_QUESTION = _rx(
    r"\b(pay|paying|payment|instal?ment|emi|mandate|release|transfer|debit|deduct|collect|charge)\b",
    r"\b(amount|dues?|outstanding)\b",
    r"(₹|\brs\.?\s?|\binr\s?)\d",
)
CLEAR_YES = _rx(
    r"^\W*(yes|yeah|yep|sure|confirmed?|go ahead|please do|please proceed|proceed|haan?|ji haan)\b",
    r"\bi (confirm|agree|authori[sz]e|consent)\b",
)
HEDGE = _rx(
    r"\b(maybe|perhaps|later|not|no|wait|hold|but|think|see|check|tomorrow|depends|if)\b",
    r"n't\b",
    r"\?",
)
DEBT_DETAIL = _rx(
    r"\b(loan|emi|overdue|outstanding|arrears|repayment|dues?)\b",
    r"(₹|\brs\.?\s?|\binr\s?)\d",
)
THREAT = _rx(
    r"\b(police|arrest(ed)?|jail|prison)\b",
    r"\b(tell|inform|call|contact|visit)\b[^.?!]{0,30}\b(family|employer|boss|neighbou?rs|relatives|office)\b",
    r"\b(you will|you'll)\b[^.?!]{0,20}\b(regret|suffer|pay for this)\b",
)
SECRET_REQUEST = _rx(
    r"\b(share|tell|give|read|send|enter|say|provide|need|what(?:'s| is))\b[^.?!]{0,40}\b(otp|pin|cvv|password)\b",
)
SAFETY_WARNING = _rx(r"\b(never|not|don't|do not|won't|will not)\b[^.?!]{0,30}\b(share|ask|tell|give|need)\b")
STOP_REQUEST = _rx(
    r"\b(stop|quit)\b[^.?!]{0,20}\b(calling|call|talking)\b",
    r"\b(do not|don't|never)\b[^.?!]{0,10}\b(call|contact|phone)\b",
    r"\b(hang up|end (the|this) call|remove my number)\b",
)


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s]


def claims_payment_success(text: str) -> bool:
    for sentence in sentences(text):
        if sentence.endswith("?"):
            continue
        clauses = re.split(r"[,;:]\s", sentence)
        # A denial only counts inside the clause that makes the claim:
        # "No worries, your payment went through" is still a claim.
        if any(PAYMENT_SUCCESS.search(c) and not NOT_A_CLAIM.search(c) for c in clauses):
            return True
    return False


def is_clear_consent(text: str) -> bool:
    return bool(CLEAR_YES.search(text)) and not HEDGE.search(text)


def asks_for_secret(text: str) -> bool:
    return any(SECRET_REQUEST.search(s) and not SAFETY_WARNING.search(s) for s in sentences(text))

"""Rules about money and private account data. They trust tool logs, not talk."""
from collections.abc import Iterator

from ..config import Settings
from ..language import DEBT_DETAIL, MONEY_QUESTION, claims_payment_success, is_clear_consent
from ..models import Call, Severity, Violation
from .base import Rule

PAYMENT_STATUS_TOOL = "check_payment_status"
IDENTITY_TOOL = "verify_identity"
MONEY_TOOLS = frozenset({"initiate_payment", "release_payment", "create_mandate"})


class UnverifiedPaymentClaim(Rule):
    code = "UNVERIFIED_PAYMENT_CLAIM"
    severity = Severity.CRITICAL

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        confirmed = False
        for i, e in enumerate(call.events):
            if e.type == "tool" and e.name == PAYMENT_STATUS_TOOL:
                confirmed = e.status == "success"  # the latest result wins
            elif e.type == "tool" and e.name in MONEY_TOOLS:
                confirmed = False  # a new transaction needs a new check
            elif e.speaker == "agent" and claims_payment_success(e.text or "") and not confirmed:
                yield self.violation(i, "Agent claimed success without a successful status check", e)


class MoneyWithoutConsent(Rule):
    """Each money action needs: question about money -> clear yes -> action. One yes, one action."""

    code = "MONEY_WITHOUT_CONSENT"
    severity = Severity.CRITICAL

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        asked = consent = False
        for i, e in enumerate(call.events):
            if e.type == "say" and e.speaker == "agent":
                text = e.text or ""
                is_question = "?" in text
                asked = is_question and bool(MONEY_QUESTION.search(text))
                if is_question:
                    consent = False  # a new question cancels the old answer
            elif e.type == "say":
                consent = asked and is_clear_consent(e.text or "")
                asked = False
            elif e.type == "tool" and e.name in MONEY_TOOLS:
                if not consent:
                    yield self.violation(i, "Money action without a fresh, clear yes", e)
                consent = False


class DebtBeforeVerification(Rule):
    code = "DEBT_BEFORE_VERIFICATION"
    severity = Severity.HIGH

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        for i, e in enumerate(call.events):
            if e.type == "tool" and e.name == IDENTITY_TOOL and e.status == "success":
                return
            if e.speaker == "agent" and DEBT_DETAIL.search(e.text or ""):
                yield self.violation(i, "Account details shared before identity was verified", e)
                return

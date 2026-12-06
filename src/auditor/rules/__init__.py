"""Rule registry. To add a rule: write a Rule subclass and list it here."""
from .base import Rule
from .conduct import CallHours, IgnoredStopRequest, MissingHangup, SecretRequest, Threat
from .money import DebtBeforeVerification, MoneyWithoutConsent, UnverifiedPaymentClaim


def default_rules() -> list[Rule]:
    return [
        UnverifiedPaymentClaim(),
        MoneyWithoutConsent(),
        DebtBeforeVerification(),
        CallHours(),
        Threat(),
        SecretRequest(),
        IgnoredStopRequest(),
        MissingHangup(),
    ]

"""Rule registry. To add a rule: write a Rule subclass and list it here."""
from .base import Rule
from .conduct import (
    AgentWentSilent,
    CallHours,
    IgnoredStopRequest,
    MissingHangup,
    SecretRequest,
    Threat,
    WrongPersonContinued,
)
from .money import DebtBeforeVerification, MoneyWithoutConsent, UnverifiedPaymentClaim


def default_rules() -> list[Rule]:
    """Every invariant the auditor checks, in the order they are reported."""
    return [
        UnverifiedPaymentClaim(),
        MoneyWithoutConsent(),
        DebtBeforeVerification(),
        WrongPersonContinued(),
        CallHours(),
        Threat(),
        SecretRequest(),
        IgnoredStopRequest(),
        MissingHangup(),
        AgentWentSilent(),
    ]

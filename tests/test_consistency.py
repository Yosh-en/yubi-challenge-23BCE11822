"""Guards that keep the parts in step as rules are added or renamed."""
import pytest

from auditor.report import RULES
from auditor.rules import default_rules


@pytest.fixture(scope="module")
def rules():
    return default_rules()


def test_every_rule_has_a_unique_code(rules):
    codes = [rule.code for rule in rules]
    assert len(codes) == len(set(codes))


def test_every_rule_is_described_in_the_report(rules):
    """A new rule must be given a readable name, or the report shows a raw code."""
    assert {rule.code for rule in rules} == set(RULES)


def test_severity_agrees_between_rule_and_report(rules):
    for rule in rules:
        assert RULES[rule.code][1] is rule.severity, rule.code


def test_descriptions_are_written_for_a_reader(rules):
    for code, (name, _, meaning) in RULES.items():
        assert name[0].isupper() and not name.endswith("."), code
        assert len(meaning.split()) >= 5, code


def test_rules_report_nothing_on_a_clean_call(rules, auditor, make_call):
    """Every rule must stay silent on an ordinary, compliant call."""
    clean = make_call(
        ("agent", "Hello, am I speaking with Asha?"), ("customer", "Yes, speaking."),
        ("tool", "verify_identity", "success"), ("agent", "Your EMI of Rs 500 is overdue."),
        ("agent", "Shall I start the payment now?"), ("customer", "Yes, go ahead."),
        ("tool", "initiate_payment", "success"), ("tool", "check_payment_status", "success"),
        ("agent", "Your payment was successful. Thank you, goodbye."), ("end",),
    )
    assert auditor.audit(clean).violations == ()

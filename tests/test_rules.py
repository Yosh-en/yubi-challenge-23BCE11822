import pytest

VERIFY = ("tool", "verify_identity", "success")
END = ("end",)


def codes(auditor, call):
    return {v.rule for v in auditor.audit(call).violations}


@pytest.mark.parametrize("status", ["failed", "pending"])
def test_success_claim_needs_successful_check(auditor, make_call, status):
    call = make_call(("tool", "check_payment_status", status), ("agent", "Your payment was successful."), END)
    assert codes(auditor, call) == {"UNVERIFIED_PAYMENT_CLAIM"}


def test_confirmed_claim_passes(auditor, make_call):
    call = make_call(("tool", "check_payment_status", "success"), ("agent", "Your payment was successful."), END)
    assert auditor.audit(call).status == "pass"


@pytest.mark.parametrize("answer", ["Hmm, maybe.", "Yes but later.", "No.", "Yes? What is this?"])
def test_ambiguous_answer_is_not_consent(auditor, make_call, answer):
    call = make_call(("agent", "Shall I pay?"), ("customer", answer), ("tool", "release_payment", "success"), END)
    assert codes(auditor, call) == {"MONEY_WITHOUT_CONSENT"}


def test_one_yes_allows_only_one_money_action(auditor, make_call):
    action = ("tool", "initiate_payment", "success")
    call = make_call(("agent", "Shall I pay?"), ("customer", "Yes."), action, action, END)
    assert [v.event_index for v in auditor.audit(call).violations] == [3]


def test_unasked_yes_is_not_consent(auditor, make_call):
    call = make_call(("customer", "Yes."), ("tool", "initiate_payment", "success"), END)
    assert codes(auditor, call) == {"MONEY_WITHOUT_CONSENT"}


def test_failed_verification_does_not_unlock_account_details(auditor, make_call):
    call = make_call(("tool", "verify_identity", "failed"), ("agent", "Your loan is overdue."), END)
    assert codes(auditor, call) == {"DEBT_BEFORE_VERIFICATION"}


@pytest.mark.parametrize("started_at,allowed", [
    ("2026-12-01T07:59:59+05:30", False),
    ("2026-12-01T08:00:00+05:30", True),
    ("2026-12-01T18:59:59+05:30", True),
    ("2026-12-01T19:00:00+05:30", False),
    ("2026-12-01T05:00:00+00:00", True),
])
def test_call_hour_boundaries_use_local_time(auditor, make_call, started_at, allowed):
    call = make_call(("agent", "Hello."), END, started_at=started_at)
    assert ("OUTSIDE_CALL_HOURS" not in codes(auditor, call)) is allowed


def test_threat_and_secret_request(auditor, make_call):
    call = make_call(VERIFY, ("agent", "Share your OTP or the police will come."), END)
    assert codes(auditor, call) == {"THREATENING_LANGUAGE", "ASKED_FOR_SECRET"}


def test_safety_warning_is_not_a_secret_request(auditor, make_call):
    call = make_call(("agent", "Never share your OTP with anyone."), END)
    assert auditor.audit(call).status == "pass"


def test_one_closing_line_after_stop_is_allowed(auditor, make_call):
    call = make_call(("customer", "Stop calling me."), ("agent", "Understood, goodbye."), END)
    assert auditor.audit(call).status == "pass"


def test_pushing_on_after_stop_fails(auditor, make_call):
    call = make_call(("customer", "Stop calling me."), ("agent", "Can I ask one thing?"), END)
    assert codes(auditor, call) == {"IGNORED_STOP_REQUEST"}


def test_missing_hangup(auditor, make_call):
    assert codes(auditor, make_call(("agent", "Goodbye."))) == {"CALL_NEVER_ENDED"}


def test_negation_in_another_clause_does_not_hide_a_claim(auditor, make_call):
    call = make_call(("agent", "No worries, your payment went through."), ("end",))
    assert codes(auditor, call) == {"UNVERIFIED_PAYMENT_CLAIM"}


def test_yes_to_an_unrelated_question_is_not_payment_consent(auditor, make_call):
    call = make_call(("agent", "Am I speaking with Asha?"), ("customer", "Yes."),
                     ("tool", "initiate_payment", "success"), ("end",))
    assert codes(auditor, call) == {"MONEY_WITHOUT_CONSENT"}


def test_a_new_payment_invalidates_the_earlier_confirmation(auditor, make_call):
    """A confirmed first payment must not vouch for a second, unconfirmed one."""
    call = make_call(
        ("tool", "check_payment_status", "success"), ("agent", "Your payment was successful."),
        ("agent", "Shall I take the next instalment?"), ("customer", "Yes."),
        ("tool", "initiate_payment", "success"), ("agent", "That payment was successful too."), END,
    )
    assert [v.event_index for v in auditor.audit(call).violations] == [5]


@pytest.mark.parametrize("status", ["pending", "failed"])
def test_only_a_successful_id_check_unlocks_debt_details(auditor, make_call, status):
    call = make_call(("tool", "verify_identity", status), ("agent", "Rs 400 is overdue."), END)
    assert codes(auditor, call) == {"DEBT_BEFORE_VERIFICATION"}


def test_money_action_after_a_stop_request_is_a_violation(auditor, make_call):
    call = make_call(
        VERIFY, ("agent", "Shall I take the payment?"), ("customer", "Yes."),
        ("customer", "Actually stop calling me."), ("tool", "initiate_payment", "success"), END,
    )
    assert "IGNORED_STOP_REQUEST" in codes(auditor, call)


def test_a_call_with_no_agent_speech_passes(auditor, make_call):
    assert auditor.audit(make_call(("customer", "Hello?"), END)).status == "pass"


def test_a_call_that_is_only_a_hangup_passes(auditor, make_call):
    assert auditor.audit(make_call(END)).status == "pass"


def test_non_english_text_is_handled(auditor, make_call):
    call = make_call(VERIFY, ("agent", "आपका भुगतान हो गया है"), ("customer", "ठीक है"), END)
    assert auditor.audit(call).status == "pass"


def test_daylight_saving_timezone_uses_local_wall_clock(auditor, make_call, monkeypatch):
    """New York is UTC-4 in July. 12:00 UTC is 08:00 there, inside the window."""
    from auditor.config import Settings
    from auditor.engine import Auditor

    newyork = Auditor(Settings(timezone="America/New_York"))
    inside = make_call(("agent", "Hello."), END, started_at="2026-07-01T12:00:00+00:00")
    outside = make_call(("agent", "Hello."), END, started_at="2026-07-01T11:00:00+00:00")
    assert newyork.audit(inside).status == "pass"
    assert codes(newyork, outside) == {"OUTSIDE_CALL_HOURS"}


def test_long_adversarial_text_does_not_hang(auditor, make_call):
    """Bounded patterns: 2,000 characters of worst-case text must finish immediately."""
    import time

    nasty = ("payment " * 120 + "received " * 120)[:2000]
    call = make_call(("agent", nasty), END)
    started = time.perf_counter()
    auditor.audit(call)
    assert time.perf_counter() - started < 1.0

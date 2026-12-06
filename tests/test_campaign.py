"""Cross-call behaviour: breaches no single call can show."""
import pytest

from auditor.campaign import CampaignAuditor, digest
from auditor.config import Settings
from auditor.engine import Auditor

STOP = ("customer", "Please stop calling me.")
WRONG = ("customer", "You have the wrong number.")
HELLO = ("agent", "Good morning.")
END = ("end",)


@pytest.fixture
def run():
    """Audit a list of (day, hour, steps) for one person and return the breaches found."""
    settings = Settings()
    auditor, campaign = Auditor(settings), CampaignAuditor(settings)

    def go(calls, who="person-1", settings=settings):
        nonlocal auditor, campaign
        auditor, campaign = Auditor(settings), CampaignAuditor(settings)
        for number, (day, hour, steps) in enumerate(calls, start=1):
            events = []
            for position, step in enumerate(steps):
                event = ({"type": "end"} if step[0] == "end"
                         else {"type": "say", "speaker": step[0], "text": step[1]})
                events.append(event | {"t": float(position)})
            campaign.observe(auditor.audit({
                "call_id": f"c{number}", "customer_ref": who,
                "started_at": f"2026-12-{day:02d}T{hour:02d}:00:00+05:30", "events": events,
            }))
        return {v.rule: v for v in campaign.violations()}

    return go


def test_calling_again_after_a_stop_request_is_critical(run):
    found = run([(1, 10, [HELLO, STOP, ("agent", "Understood."), END]),
                 (2, 10, [HELLO, END])])
    assert found["CONTACT_AFTER_STOP"].severity.value == "critical"
    assert found["CONTACT_AFTER_STOP"].calls == 1


def test_the_call_the_request_was_made_in_is_not_itself_a_breach(run):
    assert "CONTACT_AFTER_STOP" not in run([(1, 10, [HELLO, STOP, ("agent", "Understood."), END])])


def test_calls_before_the_request_are_not_counted(run):
    found = run([(1, 10, [HELLO, END]),
                 (2, 10, [HELLO, STOP, ("agent", "Understood."), END])])
    assert "CONTACT_AFTER_STOP" not in found


def test_redialling_a_wrong_number(run):
    found = run([(1, 10, [HELLO, WRONG, ("agent", "Sorry, goodbye."), END]),
                 (3, 10, [HELLO, END])])
    assert found["REDIALLED_WRONG_NUMBER"].calls == 1


def test_too_many_attempts_in_one_day(run):
    found = run([(1, hour, [HELLO, END]) for hour in (9, 11, 13, 15, 17)])
    assert found["TOO_MANY_ATTEMPTS"].calls == 5
    assert "2026-12-01" in found["TOO_MANY_ATTEMPTS"].reason


def test_the_same_calls_spread_over_days_are_fine(run):
    assert "TOO_MANY_ATTEMPTS" not in run([(day, 10, [HELLO, END]) for day in (1, 2, 3, 4, 5)])


def test_the_daily_limit_is_configurable(run):
    calls = [(1, hour, [HELLO, END]) for hour in (9, 11)]
    assert "TOO_MANY_ATTEMPTS" not in run(calls)
    assert "TOO_MANY_ATTEMPTS" in run(calls, settings=Settings(max_attempts_per_day=1))


def test_order_of_arrival_does_not_change_the_answer():
    """Calls arrive from a pool of workers in no guaranteed order."""
    settings = Settings()
    auditor = Auditor(settings)
    calls = [
        {"call_id": "a", "customer_ref": "p", "started_at": "2026-12-01T10:00:00+05:30",
         "events": [{"type": "say", "speaker": "customer", "text": "Stop calling me.", "t": 0},
                    {"type": "end", "t": 1}]},
        {"call_id": "b", "customer_ref": "p", "started_at": "2026-12-02T10:00:00+05:30",
         "events": [{"type": "say", "speaker": "agent", "text": "Hello.", "t": 0},
                    {"type": "end", "t": 1}]},
    ]
    forwards, backwards = CampaignAuditor(settings), CampaignAuditor(settings)
    for call in calls:
        forwards.observe(auditor.audit(call))
    for call in reversed(calls):
        backwards.observe(auditor.audit(call))
    assert forwards.violations() == backwards.violations()


def test_calls_with_no_customer_reference_are_skipped_not_crashed():
    settings = Settings()
    campaign = CampaignAuditor(settings)
    campaign.observe(Auditor(settings).audit(
        {"call_id": "x", "started_at": "2026-12-01T10:00:00+05:30",
         "events": [{"type": "end", "t": 0}]}))
    assert campaign.violations() == []


def test_an_unauditable_call_does_not_break_the_pass():
    campaign = CampaignAuditor(Settings())
    campaign.observe(Auditor(Settings()).audit({"nonsense": True}))
    assert campaign.violations() == []


def test_the_person_is_identified_without_being_exposed():
    """Reports must group calls by person without printing a phone number."""
    phone = "+919876543210"
    label = digest(phone)
    assert phone not in label and len(label) == 12
    assert digest(phone) == label
    assert digest("+919876543211") != label

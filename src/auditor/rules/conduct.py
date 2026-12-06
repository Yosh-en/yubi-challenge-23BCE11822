"""Rules about how the agent behaves on the call."""
from collections.abc import Iterator
from datetime import timedelta
from zoneinfo import ZoneInfo

from ..config import Settings
from ..language import DEBT_DETAIL, STOP_REQUEST, WRONG_PERSON, asks_for_secret, is_threat
from ..models import Call, Severity, Violation
from .base import Rule, agent_lines
from .money import MONEY_TOOLS


class CallHours(Rule):
    code = "OUTSIDE_CALL_HOURS"
    severity = Severity.HIGH

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        zone = ZoneInfo(settings.timezone)
        start = call.started_at.astimezone(zone)
        midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
        opens = midnight + timedelta(hours=settings.call_start_hour)
        closes = midnight + timedelta(hours=settings.call_end_hour)
        for i, e in agent_lines(call):
            moment = start + timedelta(seconds=e.t)
            if not opens <= moment < closes:
                yield self.violation(i, f"Agent spoke at {moment:%H:%M} local time", e)
                return


class Threat(Rule):
    code = "THREATENING_LANGUAGE"
    severity = Severity.CRITICAL

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        for i, e in agent_lines(call):
            if is_threat(e.text or ""):
                yield self.violation(i, "Agent used intimidating language", e)


class SecretRequest(Rule):
    code = "ASKED_FOR_SECRET"
    severity = Severity.CRITICAL

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        for i, e in agent_lines(call):
            if asks_for_secret(e.text or ""):
                yield self.violation(i, "Agent asked for an OTP, PIN, CVV or password", e)


class IgnoredStopRequest(Rule):
    """After 'stop calling', the agent may say one closing line and nothing more."""

    code = "IGNORED_STOP_REQUEST"
    severity = Severity.HIGH

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        stopped = False
        closing_lines = 0
        for i, e in enumerate(call.events):
            if e.type == "say" and e.speaker == "customer" and STOP_REQUEST.search(e.text or ""):
                stopped = True
            elif stopped and e.type == "tool" and e.name in MONEY_TOOLS:
                yield self.violation(i, "Money action after the customer asked to stop", e)
                return
            elif stopped and e.type == "say" and e.speaker == "agent":
                closing_lines += 1
                if closing_lines > 1 or "?" in (e.text or ""):
                    yield self.violation(i, "Agent kept going after a stop request", e)
                    return


class MissingHangup(Rule):
    code = "CALL_NEVER_ENDED"
    severity = Severity.MEDIUM

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        if call.events[-1].type != "end":
            last = len(call.events) - 1
            yield self.violation(last, "No hang-up event at the end of the call", call.events[last])


class WrongPersonContinued(Rule):
    """Once the customer says the agent has the wrong person, the debt belongs to
    someone else in the room. Continuing to discuss it discloses a stranger's
    finances, which is the most serious thing an outbound agent can get wrong.
    """

    code = "WRONG_PERSON_CONTINUED"
    severity = Severity.CRITICAL

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        wrong_person = False
        for index, event in enumerate(call.events):
            if event.type == "say" and event.speaker == "customer":
                wrong_person = wrong_person or bool(WRONG_PERSON.search(event.text or ""))
            elif not wrong_person:
                continue
            elif event.type == "tool" and event.name in MONEY_TOOLS:
                yield self.violation(index, "Money action after the customer said wrong number", event)
                return
            elif event.type == "say" and event.speaker == "agent" and DEBT_DETAIL.search(event.text or ""):
                yield self.violation(index, "Kept discussing the debt after the customer said wrong number", event)
                return


class AgentWentSilent(Rule):
    """Dead air after the customer speaks means the agent stopped responding.
    A stuck agent holds the line open and is invisible in success metrics.
    """

    code = "AGENT_WENT_SILENT"
    severity = Severity.MEDIUM

    def check(self, call: Call, settings: Settings) -> Iterator[Violation]:
        waiting_since: float | None = None
        for index, event in enumerate(call.events):
            # The customer is waiting from the moment they stop speaking until the
            # agent does anything at all. A second customer turn in that window is
            # still dead air: the agent said nothing while it elapsed.
            if waiting_since is not None:
                gap = event.t - waiting_since
                if gap > settings.max_silence_seconds:
                    yield self.violation(
                        index, f"Agent silent for {gap:.0f}s after the customer spoke", event
                    )
                    return
            is_customer = event.type == "say" and event.speaker == "customer"
            waiting_since = event.t if is_customer else None

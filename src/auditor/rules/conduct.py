"""Rules about how the agent behaves on the call."""
from collections.abc import Iterator
from datetime import timedelta
from zoneinfo import ZoneInfo

from ..config import Settings
from ..language import STOP_REQUEST, THREAT, asks_for_secret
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
            if THREAT.search(e.text or ""):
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

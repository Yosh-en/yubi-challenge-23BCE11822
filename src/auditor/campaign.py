"""Checks that only exist across calls.

Every per-call rule is stateless, which is what lets the auditor spread over
processes. Some breaches are invisible that way: ringing someone fifteen times
in a day is fifteen individually faultless calls. This second pass reads the
results of the first, groups them by person, and applies the rules that need
more than one call to see.

State per person is bounded: the times they were called, and when they first
asked not to be. Nothing about what was said is kept here.
"""
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256

from .config import Settings
from .models import AuditResult, CampaignViolation, Severity, Signal

DIGEST_LENGTH = 12


def digest(customer_ref: str) -> str:
    """A short, stable, one-way label for a person, so reports identify without exposing."""
    return sha256(customer_ref.encode("utf-8")).hexdigest()[:DIGEST_LENGTH]


@dataclass
class History:
    """What we need to remember about one person. Bounded, and never their words."""

    call_times: list[datetime] = field(default_factory=list)
    asked_to_stop_at: datetime | None = None
    wrong_number_at: datetime | None = None

    def record(self, result: AuditResult) -> None:
        """Fold one audited call in, keeping only times and standing instructions."""
        if result.started_at is None:
            return
        self.call_times.append(result.started_at)
        if Signal.STOP_REQUESTED in result.signals:
            self.asked_to_stop_at = min(filter(None, (self.asked_to_stop_at, result.started_at)))
        if Signal.WRONG_NUMBER in result.signals:
            self.wrong_number_at = min(filter(None, (self.wrong_number_at, result.started_at)))


class CampaignAuditor:
    """Groups audited calls by person and applies the cross-call invariants."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.histories: dict[str, History] = defaultdict(History)

    def observe(self, result: AuditResult) -> None:
        """Fold one audited call into its person's history."""
        if result.customer_ref:
            self.histories[result.customer_ref].record(result)

    def observe_all(self, results: Iterable[AuditResult]) -> Iterator[AuditResult]:
        """Pass results through unchanged while folding each one in."""
        for result in results:
            self.observe(result)
            yield result

    def violations(self) -> list[CampaignViolation]:
        """Every cross-call breach found, worst first."""
        found: list[CampaignViolation] = []
        for customer_ref, history in self.histories.items():
            found.extend(self._for_one(digest(customer_ref), history))
        found.sort(key=lambda v: (list(Severity).index(v.severity), -v.calls))
        return found

    def _for_one(self, customer: str, history: History) -> Iterator[CampaignViolation]:
        times = sorted(history.call_times)

        if history.asked_to_stop_at is not None:
            after = sum(1 for t in times if t > history.asked_to_stop_at)
            if after:
                yield CampaignViolation(
                    rule="CONTACT_AFTER_STOP", severity=Severity.CRITICAL, customer=customer,
                    reason=f"Called {after} more time(s) after asking not to be contacted",
                    calls=after,
                )

        if history.wrong_number_at is not None:
            after = sum(1 for t in times if t > history.wrong_number_at)
            if after:
                yield CampaignViolation(
                    rule="REDIALLED_WRONG_NUMBER", severity=Severity.HIGH, customer=customer,
                    reason=f"Called {after} more time(s) after being told it was the wrong number",
                    calls=after,
                )

        worst_day, worst_count = _busiest_day(times, self.settings.max_attempts_per_day)
        if worst_day is not None:
            yield CampaignViolation(
                rule="TOO_MANY_ATTEMPTS", severity=Severity.HIGH, customer=customer,
                reason=f"{worst_count} calls on {worst_day}, over the limit of "
                       f"{self.settings.max_attempts_per_day}",
                calls=worst_count,
            )


def _busiest_day(times: list[datetime], limit: int) -> tuple[str | None, int]:
    """The calendar day with the most calls, if it exceeds the limit."""
    per_day: dict[str, int] = defaultdict(int)
    for moment in times:
        per_day[moment.date().isoformat()] += 1
    if not per_day:
        return None, 0
    day, count = max(per_day.items(), key=lambda item: item[1])
    return (day, count) if count > limit else (None, count)

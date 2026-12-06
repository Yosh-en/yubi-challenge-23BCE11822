"""The interface every invariant check follows."""
from abc import ABC, abstractmethod
from collections.abc import Iterator

from ..config import Settings
from ..models import Call, Event, Severity, Violation
from ..redact import redact


class Rule(ABC):
    """A rule reads one call and yields every place the invariant breaks.

    Rules keep no state between calls, so calls can be audited in parallel.
    """

    code: str
    severity: Severity

    @abstractmethod
    def check(self, call: Call, settings: Settings) -> Iterator[Violation]: ...

    def violation(self, index: int, reason: str, event: Event) -> Violation:
        """Build a violation, redacting the line it quotes as evidence."""
        detail = event.text if event.type == "say" else event.name
        return Violation(
            rule=self.code,
            severity=self.severity,
            event_index=index,
            reason=reason,
            evidence=redact(detail or "")[:200],
        )


def agent_lines(call: Call) -> Iterator[tuple[int, Event]]:
    """Yield only the turns the agent spoke, with their index in the call."""
    for index, event in enumerate(call.events):
        if event.type == "say" and event.speaker == "agent":
            yield index, event

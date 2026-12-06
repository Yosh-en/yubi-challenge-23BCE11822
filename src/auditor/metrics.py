"""Precision and recall: how much is caught, and how often the alarm is false."""
from collections import Counter
from collections.abc import Iterable

from .models import AuditResult


class Scoreboard:
    def __init__(self) -> None:
        self.tp: Counter[str] = Counter()
        self.fp: Counter[str] = Counter()
        self.fn: Counter[str] = Counter()
        self.statuses: Counter[str] = Counter()

    def add(self, expected: Iterable[str], result: AuditResult) -> None:
        """Record one call: what was planted against what the rules found."""
        want, got = set(expected), {v.rule for v in result.violations}
        self.tp.update(want & got)
        self.fp.update(got - want)
        self.fn.update(want - got)
        self.statuses[result.status] += 1

    @staticmethod
    def _ratio(hit: int, miss: int) -> float | None:
        return round(hit / (hit + miss), 3) if hit + miss else None

    def summary(self) -> dict:
        """Precision and recall overall and per rule, with None where nothing applies."""
        rules = sorted(set(self.tp) | set(self.fp) | set(self.fn))
        tp, fp, fn = (sum(c.values()) for c in (self.tp, self.fp, self.fn))
        return {
            "calls": dict(self.statuses),
            "precision": self._ratio(tp, fp),
            "recall": self._ratio(tp, fn),
            "per_rule": {
                r: {
                    "caught": self.tp[r], "false_alarms": self.fp[r], "missed": self.fn[r],
                    "precision": self._ratio(self.tp[r], self.fp[r]),
                    "recall": self._ratio(self.tp[r], self.fn[r]),
                }
                for r in rules
            },
        }

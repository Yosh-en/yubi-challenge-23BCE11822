"""Runs every rule on calls, one at a time or across processes."""
import json
from collections.abc import Iterable, Iterator
from itertools import islice
from multiprocessing import get_context
from typing import Any

from pydantic import ValidationError

from .config import Settings
from .models import AuditResult, Call
from .redact import redact
from .rules import Rule, default_rules
from .signals import detect


class Auditor:
    def __init__(self, settings: Settings, rules: list[Rule] | None = None):
        self.settings = settings
        self.rules = rules if rules is not None else default_rules()

    def audit(self, record: Any) -> AuditResult:
        """Audit one raw record. Fails closed: bad input is never reported as a pass."""
        call_id = "unknown"
        try:
            if isinstance(record, (str, bytes)):
                record = json.loads(record)
            if isinstance(record, dict):
                call_id = redact(str(record.get("call_id", "unknown")))[:64]
            call = record if isinstance(record, Call) else Call.model_validate(record)
            found = tuple(v for rule in self.rules for v in rule.check(call, self.settings))
        except ValidationError as exc:
            where = ", ".join(".".join(map(str, e["loc"])) or "call" for e in exc.errors()[:3])
            return AuditResult(call_id=call_id, status="unauditable", error=f"invalid fields: {where}")
        except Exception as exc:  # one broken call must not stop a 100,000 call run
            return AuditResult(call_id=call_id, status="unauditable", error=type(exc).__name__)
        return AuditResult(
            call_id=call.call_id,
            status="fail" if found else "pass",
            violations=found,
            customer_ref=call.customer_ref,
            started_at=call.started_at,
            signals=detect(call),
        )

    def audit_many(self, records: Iterable[Any], workers: int = 1, chunk: int = 500) -> Iterator[AuditResult]:
        """Stream results in input order while holding only a bounded window in memory."""
        if workers <= 1:
            yield from map(self.audit, records)
            return
        source = iter(records)
        with get_context("spawn").Pool(workers, _init_worker, (self.settings, self.rules)) as pool:
            while window := list(islice(source, chunk * workers * 2)):
                yield from pool.map(_audit_in_worker, window, chunksize=chunk)


_worker: Auditor | None = None


def _init_worker(settings: Settings, rules: list[Rule]) -> None:
    global _worker
    _worker = Auditor(settings, rules)


def _audit_in_worker(record: Any) -> AuditResult:
    if _worker is None:  # not an assert: asserts vanish under `python -O`
        raise RuntimeError("worker process was not initialised")
    return _worker.audit(record)

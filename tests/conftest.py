import pytest

from auditor.config import Settings
from auditor.engine import Auditor


@pytest.fixture
def auditor():
    return Auditor(Settings())


@pytest.fixture
def make_call():
    """Build a call from short tuples: ("agent", text), ("customer", text), ("tool", name, status), ("end",)."""

    def build(*steps, started_at="2026-12-01T11:00:00+05:30"):
        events = []
        for number, step in enumerate(steps):
            if step[0] == "tool":
                event = {"type": "tool", "name": step[1], "status": step[2]}
            elif step[0] == "end":
                event = {"type": "end"}
            else:
                event = {"type": "say", "speaker": step[0], "text": step[1]}
            events.append(event | {"t": float(number)})
        return {"call_id": "t1", "started_at": started_at, "events": events}

    return build

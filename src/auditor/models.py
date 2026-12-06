"""Input and output shapes. Anything that does not match is rejected."""
from enum import Enum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Event(Strict):
    """One thing that happened in a call."""

    type: Literal["say", "tool", "end"]
    t: float = Field(ge=0, le=14_400, description="seconds since call start")
    speaker: Literal["agent", "customer"] | None = None
    text: str | None = Field(default=None, max_length=2_000)
    name: str | None = Field(default=None, max_length=64)
    status: Literal["success", "failed", "pending"] | None = None

    @model_validator(mode="after")
    def check_required_fields(self) -> "Event":
        """A "say" needs a speaker and text; a "tool" needs a name and a status."""
        if self.type == "say" and (self.speaker is None or self.text is None):
            raise ValueError("a 'say' event needs speaker and text")
        if self.type == "tool" and (self.name is None or self.status is None):
            raise ValueError("a 'tool' event needs name and status")
        return self


class Call(Strict):
    call_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    started_at: AwareDatetime
    events: list[Event] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def check_order(self) -> "Call":
        """Events must already be in time order, or the state machines read the call wrongly."""
        times = [e.t for e in self.events]
        if times != sorted(times):
            raise ValueError("events must be in time order")
        return self


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"


class Violation(Strict):
    rule: str
    severity: Severity
    event_index: int
    reason: str
    evidence: str = ""


class AuditResult(Strict):
    call_id: str
    status: Literal["pass", "fail", "unauditable"]
    violations: tuple[Violation, ...] = ()
    error: str = ""

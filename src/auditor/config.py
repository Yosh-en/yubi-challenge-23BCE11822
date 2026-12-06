"""Runtime settings, read from environment variables."""
import os
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo


def _int(name: str, default: int, low: int, high: int) -> int:
    """Read a whole number from the environment, or fail with a message naming the variable."""
    raw = os.getenv(name) or str(default)
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{name} must be a whole number, got {raw!r}") from None
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}, got {value}")
    return value


@dataclass(frozen=True)
class Settings:
    timezone: str = "Asia/Kolkata"
    call_start_hour: int = 8
    call_end_hour: int = 19
    max_silence_seconds: int = 45
    max_attempts_per_day: int = 3
    workers: int = 2
    max_batch: int = 500
    max_body_bytes: int = 2_000_000
    api_key: str = field(default="", repr=False)  # never printed in logs

    @classmethod
    def from_env(cls) -> "Settings":
        """Build settings from the environment, failing immediately on a bad value."""
        settings = cls(
            timezone=os.getenv("AUDIT_TIMEZONE") or "Asia/Kolkata",
            call_start_hour=_int("AUDIT_CALL_START_HOUR", 8, 0, 23),
            call_end_hour=_int("AUDIT_CALL_END_HOUR", 19, 1, 24),
            max_silence_seconds=_int("AUDIT_MAX_SILENCE_SECONDS", 45, 5, 600),
            max_attempts_per_day=_int("AUDIT_MAX_ATTEMPTS_PER_DAY", 3, 1, 50),
            workers=_int("AUDIT_WORKERS", 2, 1, 64),
            max_batch=_int("AUDIT_MAX_BATCH", 500, 1, 10_000),
            max_body_bytes=_int("AUDIT_MAX_BODY_BYTES", 2_000_000, 1_000, 50_000_000),
            api_key=os.getenv("AUDIT_API_KEY", "").strip(),
        )
        if settings.call_start_hour >= settings.call_end_hour:
            raise ValueError("call start hour must be before call end hour")
        ZoneInfo(settings.timezone)  # fail fast on a bad timezone
        return settings

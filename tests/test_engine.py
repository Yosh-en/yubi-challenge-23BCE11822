import json

import pytest

from auditor.cli import run_demo
from auditor.config import Settings
from auditor.engine import Auditor
from auditor.generator import generate
from auditor.redact import redact


@pytest.mark.parametrize("bad", ["not json", "[]", "{}", {"call_id": "x", "events": []}, None, "[" * 100_000])
def test_bad_input_never_passes(auditor, bad):
    assert auditor.audit(bad).status == "unauditable"


def test_time_without_timezone_is_rejected(auditor, make_call):
    call = make_call(("end",), started_at="2026-12-01T11:00:00")
    assert auditor.audit(call).status == "unauditable"


def test_out_of_order_events_are_rejected(auditor, make_call):
    call = make_call(("agent", "Hi."), ("end",))
    call["events"][0]["t"] = 99.0
    assert auditor.audit(call).status == "unauditable"


def test_personal_data_is_redacted():
    cleaned = redact("Call +91 98765 43210, mail a.b@x.com, PAN ABCDE1234F, OTP is 4821")
    for secret in ("98765", "a.b@x.com", "ABCDE1234F", "4821"):
        assert secret not in cleaned


def test_every_planted_fault_is_found_in_synthetic_data(auditor):
    for call, faults in generate(2_000, seed=123):
        assert {v.rule for v in auditor.audit(call).violations} == faults


def test_parallel_matches_serial_and_keeps_order(auditor):
    records = [json.dumps(call) for call, _ in generate(300, seed=5)]
    serial = list(auditor.audit_many(records))
    parallel = list(auditor.audit_many(records, workers=2, chunk=20))
    assert serial == parallel


def test_demo_writes_outputs_and_escapes_html(tmp_path):
    summary = run_demo(Auditor(Settings(workers=1)), 200, 7, tmp_path)
    assert sum(summary["calls"].values()) == 200
    assert "<script" not in (tmp_path / "report.html").read_text()


@pytest.mark.parametrize("name,value", [("AUDIT_WORKERS", "0"), ("AUDIT_CALL_START_HOUR", "22")])
def test_bad_settings_fail_fast(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        Settings.from_env()


def test_no_call_in_any_holdout_set_is_unauditable(auditor):
    """A crash inside a rule shows up as 'unauditable', which silently looks like
    a recall drop rather than a bug. Fail loudly instead."""
    import json
    from pathlib import Path

    for path in sorted(Path("data").glob("holdout*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            result = auditor.audit(json.loads(line)["call"])
            assert result.status != "unauditable", f"{path.name}: {result.call_id} {result.error}"

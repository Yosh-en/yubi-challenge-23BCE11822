"""End-to-end command line behaviour: exit codes, bad input, missing files."""
import json

import pytest

from auditor.cli import main

GOOD = {
    "call_id": "ok-1", "started_at": "2026-12-01T11:00:00+05:30",
    "events": [{"type": "say", "speaker": "agent", "text": "Hello.", "t": 1}, {"type": "end", "t": 2}],
}
BAD = {
    "call_id": "bad-1", "started_at": "2026-12-01T11:00:00+05:30",
    "events": [{"type": "say", "speaker": "agent", "text": "Share your OTP.", "t": 1}, {"type": "end", "t": 2}],
}


def write(tmp_path, name, rows):
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(r) if isinstance(r, dict) else r for r in rows), encoding="utf-8")
    return path


def test_clean_file_exits_zero(tmp_path, capsys):
    assert main(["audit", str(write(tmp_path, "c.jsonl", [GOOD, GOOD]))]) == 0
    assert capsys.readouterr().out.count('"pass"') == 2


def test_violation_exits_one(tmp_path):
    assert main(["audit", str(write(tmp_path, "v.jsonl", [GOOD, BAD]))]) == 1


def test_blank_lines_and_junk_are_tolerated(tmp_path, capsys):
    path = write(tmp_path, "m.jsonl", [GOOD, "", "   ", "not json at all", GOOD])
    assert main(["audit", str(path)]) == 1  # the junk line is unauditable, so not a pass
    out = capsys.readouterr().out
    assert out.count('"pass"') == 2 and out.count('"unauditable"') == 1


def test_missing_file_reports_cleanly(tmp_path, capsys):
    assert main(["audit", str(tmp_path / "nope.jsonl")]) == 2
    assert "auditor:" in capsys.readouterr().err


def test_malformed_labelled_file_names_the_line(tmp_path, capsys):
    path = write(tmp_path, "e.jsonl", ['{"expected": [], "call": {}}', "{oops"])
    assert main(["evaluate", str(path)]) == 2
    assert "line 2" in capsys.readouterr().err


def test_bad_environment_variable_reports_cleanly(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("AUDIT_WORKERS", "lots")
    assert main(["audit", str(write(tmp_path, "c.jsonl", [GOOD]))]) == 2
    assert "AUDIT_WORKERS" in capsys.readouterr().err


@pytest.mark.parametrize("calls", ["0", "-5"])
def test_demo_rejects_a_silly_call_count(calls, tmp_path):
    with pytest.raises(SystemExit):
        main(["demo", "--calls", calls, "--out", str(tmp_path)])


def test_demo_writes_all_three_outputs(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_WORKERS", "1")
    assert main(["demo", "--calls", "300", "--out", str(tmp_path)]) == 0
    for name in ("report.html", "summary.json", "violations.jsonl"):
        assert (tmp_path / name).stat().st_size > 0

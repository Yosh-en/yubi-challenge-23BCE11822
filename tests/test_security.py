"""Security behaviour: what must never leak, and what must never be trusted."""
import json

import pytest
from fastapi.testclient import TestClient

from auditor.api import create_app
from auditor.cli import run_demo
from auditor.config import Settings
from auditor.engine import Auditor
from auditor.report import render

KEY = "s" * 48


@pytest.fixture
def client():
    return TestClient(create_app(Settings(api_key=KEY)))


def test_the_api_key_is_not_in_the_settings_repr():
    """Settings end up in logs and tracebacks; the key must not travel with them."""
    assert KEY not in repr(Settings(api_key=KEY))


def test_health_check_leaks_nothing(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_interactive_docs_and_schema_are_off(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_an_unexpected_failure_returns_no_internals(monkeypatch):
    """The caller sees a bare 500; the detail stays in the server log."""
    monkeypatch.setattr(
        "auditor.engine.Auditor.audit",
        lambda self, record: (_ for _ in ()).throw(RuntimeError("database password is hunter2")),
    )
    quiet = TestClient(create_app(Settings(api_key=KEY)), raise_server_exceptions=False)
    response = quiet.post("/v1/audit", json={"calls": [{}]}, headers={"X-API-Key": KEY})
    assert response.status_code == 500
    assert "hunter2" not in response.text and response.json() == {"detail": "internal error"}


def test_a_wrong_key_says_nothing_about_the_real_one(client):
    response = client.post("/v1/audit", json={"calls": [{}]}, headers={"X-API-Key": "s" * 47})
    assert response.status_code == 401 and KEY not in response.text


def test_unknown_fields_are_rejected_rather_than_ignored(client):
    body = {"calls": [{}], "debug": True}
    assert client.post("/v1/audit", json=body, headers={"X-API-Key": KEY}).status_code == 422


def test_personal_data_never_reaches_the_evidence(auditor, make_call):
    call = make_call(
        ("tool", "verify_identity", "success"),
        ("agent", "Confirm PAN ABCDE1234F and the OTP 448219, then pay Rs 500 on 9876543210."),
        ("agent", "Please share the OTP you just got."), ("end",),
    )
    evidence = " ".join(v.evidence for v in auditor.audit(call).violations)
    for secret in ("ABCDE1234F", "448219", "9876543210"):
        assert secret not in evidence


def test_a_hostile_call_id_cannot_inject_html(auditor):
    """An unauditable call keeps its raw id, so the report must escape it."""
    nasty = {"call_id": "<script>alert(1)</script>", "events": []}
    result = auditor.audit(nasty)
    assert result.status == "unauditable"
    page = render({"calls": {"unauditable": 1}, "per_rule": {}}, [result], 0.1)
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


def test_the_report_runs_no_code_at_all(tmp_path):
    summary = run_demo(Auditor(Settings(workers=1)), 400, 7, tmp_path)
    page = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert summary["calls"]
    for danger in ("<script", "javascript:", "onclick=", "onerror=", "<iframe", "http://", "https://"):
        assert danger not in page
    assert "default-src 'none'" in page


def test_violations_file_is_valid_json_on_every_line(tmp_path):
    run_demo(Auditor(Settings(workers=1)), 400, 7, tmp_path)
    for line in (tmp_path / "violations.jsonl").read_text(encoding="utf-8").splitlines():
        assert json.loads(line)["status"] in {"fail", "unauditable"}

import pytest
from fastapi.testclient import TestClient

from auditor.api import create_app
from auditor.config import Settings

KEY = "k" * 40


@pytest.fixture
def client():
    return TestClient(create_app(Settings(api_key=KEY, max_batch=2, max_body_bytes=5_000)))


def test_server_refuses_to_start_without_a_strong_key():
    with pytest.raises(RuntimeError):
        create_app(Settings(api_key="short"))


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}])
def test_audit_requires_key(client, headers):
    assert client.post("/v1/audit", json={"calls": [{}]}, headers=headers).status_code == 401


def test_audit_returns_result_per_call(client, make_call):
    body = {"calls": [make_call(("agent", "Hi."), ("end",)), {"bad": 1}]}
    response = client.post("/v1/audit", json=body, headers={"X-API-Key": KEY})
    assert [r["status"] for r in response.json()] == ["pass", "unauditable"]


def test_limits(client):
    headers = {"X-API-Key": KEY}
    assert client.post("/v1/audit", json={"calls": [{}] * 3}, headers=headers).status_code == 422
    assert client.post("/v1/audit", content=b"x" * 6_000, headers=headers).status_code == 413

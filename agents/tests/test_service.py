import json

import pytest
from fastapi.testclient import TestClient

from banking_agents import sdk_integration
from banking_agents import service
from banking_agents.tools import CoreTools

client = TestClient(service.app)


@pytest.mark.parametrize("path", ["/health", "/openapi.json"])
def test_service_health_and_schema_are_available(path):
    response = client.get(path)
    assert response.status_code == 200


def test_health_declares_deterministic_mock():
    assert client.get("/health").json() == {"status": "ok", "mode": "deterministic-mock"}


def test_chat_delegates_to_agent_system():
    result = client.post("/chat", json={"message": "show balance"})
    assert result.status_code == 200
    assert result.json()["agent"] == "account"
    assert result.json()["handoff_from"] == "triage"


def test_chat_blocks_sensitive_request_before_tools():
    result = client.post("/chat", json={"message": "show my IBAN"})
    assert result.status_code == 200
    assert result.json()["blocked"] is True
    assert result.json()["tools"] == []


@pytest.mark.parametrize("message", ["", "x" * 501])
def test_chat_rejects_empty_or_oversized_request(message):
    assert client.post("/chat", json={"message": message}).status_code == 422


def test_chat_reports_core_api_errors(monkeypatch):
    class FailedAgentSystem:
        def run(self, _message):
            raise RuntimeError("Core API is unavailable")

    monkeypatch.setattr(service, "system", FailedAgentSystem())
    response = client.post("/chat", json={"message": "balance"})
    assert response.status_code == 502 and response.json()["detail"] == "Core API is unavailable"


def test_chat_reports_invalid_tool_input(monkeypatch):
    class FailedAgentSystem:
        def run(self, _message):
            raise ValueError("Invalid synthetic reference")

    monkeypatch.setattr(service, "system", FailedAgentSystem())
    response = client.post("/chat", json={"message": "balance"})
    assert response.status_code == 502


def test_agent_sdk_integration_is_optional_boolean():
    assert isinstance(sdk_integration.SDK_AVAILABLE, bool)


def test_request_decodes_json_response(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({"balance": "2450.00"}).encode()

    monkeypatch.setattr("banking_agents.tools.urlopen", lambda *_args, **_kwargs: Response())
    assert CoreTools("http://core")._request("GET", "/account") == {"balance": "2450.00"}


def test_request_encodes_body_and_sets_method(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"ok":true}'

    def fake_open(request, timeout):
        captured.update(method=request.method, body=request.data, timeout=timeout,
                        content_type=request.headers.get("Content-type"))
        return Response()

    monkeypatch.setattr("banking_agents.tools.urlopen", fake_open)
    result = CoreTools("http://core")._request("POST", "/review", {"reviewer": "Human"})
    assert result == {"ok": True}
    assert captured == {"method": "POST", "body": b'{"reviewer": "Human"}', "timeout": 5,
                        "content_type": "application/json"}


def test_request_translates_http_errors(monkeypatch):
    from urllib.error import HTTPError

    def fail(*_args, **_kwargs):
        raise HTTPError("url", 503, "unavailable", {}, None)

    monkeypatch.setattr("banking_agents.tools.urlopen", fail)
    with pytest.raises(RuntimeError, match="HTTP 503"):
        CoreTools("http://core")._request("GET", "/health")


@pytest.mark.parametrize("failure", [OSError("network down"), TimeoutError("late")])
def test_request_translates_connection_failures(monkeypatch, failure):
    from urllib.error import URLError

    def fail(*_args, **_kwargs):
        raise URLError(failure)

    monkeypatch.setattr("banking_agents.tools.urlopen", fail)
    with pytest.raises(RuntimeError, match="unavailable"):
        CoreTools("http://core")._request("GET", "/health")


def test_request_translates_direct_timeout(monkeypatch):
    def fail(*_args, **_kwargs):
        raise TimeoutError("late")

    monkeypatch.setattr("banking_agents.tools.urlopen", fail)
    with pytest.raises(RuntimeError, match="unavailable"):
        CoreTools("http://core")._request("GET", "/health")


def test_review_uses_core_api_when_configured(monkeypatch):
    tools = CoreTools("http://core")
    calls = []

    def request(method, path, body=None):
        calls.append((method, path, body))
        return {"decision": "APPROVE"}

    monkeypatch.setattr(tools, "_request", request)
    assert tools.review_flag("123", "Analyst", "APPROVE") == {"decision": "APPROVE"}
    assert calls == [("POST", "/api/v1/fraud/123/review", {"reviewer": "Analyst", "decision": "APPROVE"})]


def test_remote_tools_read_core_data(monkeypatch):
    tools = CoreTools("http://core")
    paths = []

    def request(method, path, body=None):
        paths.append(path)
        if path.endswith("/transactions"):
            return [{"transaction_ref": "SYN-TXN-0001"}]
        if path.endswith("/fraud/queue"):
            return [{"id": "flag"}]
        if "/payments/" in path:
            return {"status": "PENDING"}
        return {"balance": "100.00", "currency": "EUR"}

    monkeypatch.setattr(tools, "_request", request)
    assert tools.balance("SYN-A-0001")["balance"] == "100.00"
    assert tools.statement("SYN-A-0001")[0]["transaction_ref"] == "SYN-TXN-0001"
    assert tools.payment_status("SYN-TXN-0001")["status"] == "PENDING"
    assert tools.fraud_queue() == [{"id": "flag"}]
    assert len(paths) == 4


def test_tool_network_failures_are_not_silently_replaced_by_mock(monkeypatch):
    tools = CoreTools("http://core")

    def fail(*_args, **_kwargs):
        raise RuntimeError("Core API is unavailable")

    monkeypatch.setattr(tools, "_request", fail)
    with pytest.raises(RuntimeError, match="unavailable"):
        tools.balance("SYN-A-0001")


@pytest.mark.parametrize(
    "method,result",
    [("balance", {}), ("statement", {}), ("payment_status", {}), ("fraud_queue", {})],
)
def test_invalid_core_api_payloads_are_reported(monkeypatch, method, result):
    tools = CoreTools("http://core")
    monkeypatch.setattr(tools, "_request", lambda *_args, **_kwargs: result)
    with pytest.raises(RuntimeError, match="invalid"):
        getattr(tools, method)("SYN-TXN-0001" if method == "payment_status" else "SYN-A-0001") if method != "fraud_queue" else getattr(tools, method)()

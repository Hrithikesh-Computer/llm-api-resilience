import io
import json
import urllib.error

import pytest

from llm_resilience.transport import (
    HttpStatusError,
    HttpTransport,
    InvalidResponseError,
    MAX_REQUEST_BYTES,
    RequestTooLargeError,
    RequestValidationError,
    TransportNetworkError,
    TransportTimeoutError,
)


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self) -> bytes:
        return self.body


def test_post_returns_json_object_and_sends_auth(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse(b'{"choices": []}')

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    transport = HttpTransport("https://example.test/v1", "test-key")

    result = transport.post("/chat/completions", {"model": "test"})

    assert result == {"choices": []}
    assert captured == {
        "url": "https://example.test/v1/chat/completions",
        "authorization": "Bearer test-key",
        "payload": {"model": "test"},
        "timeout": 30,
    }


def test_http_status_error_exposes_status_without_body(monkeypatch):
    def fake_urlopen(request, timeout):
        raise urllib.error.HTTPError(
            request.full_url,
            429,
            "Too Many Requests",
            hdrs=None,
            fp=io.BytesIO(b"sensitive provider body"),
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    transport = HttpTransport("https://example.test/v1", "test-key")

    with pytest.raises(HttpStatusError, match="HTTP 429") as error:
        transport.post("/chat/completions", {})

    assert error.value.status_code == 429
    assert "sensitive provider body" not in str(error.value)


@pytest.mark.parametrize(
    ("reason", "error_type"),
    [
        (TimeoutError("timed out"), TransportTimeoutError),
        (OSError("connection failed"), TransportNetworkError),
    ],
)
def test_url_errors_are_classified(monkeypatch, reason, error_type):
    def fake_urlopen(request, timeout):
        raise urllib.error.URLError(reason)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    transport = HttpTransport("https://example.test/v1", "test-key")

    with pytest.raises(error_type):
        transport.post("/chat/completions", {})


@pytest.mark.parametrize("body", [b"not json", b"[]", b"\xff"])
def test_invalid_response_bodies_are_classified(monkeypatch, body):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout: FakeResponse(body),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")

    with pytest.raises(InvalidResponseError):
        transport.post("/chat/completions", {})


def test_request_at_one_mibibyte_is_accepted(monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout: FakeResponse(b'{"ok": true}'),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")
    payload = {"content": "x" * (MAX_REQUEST_BYTES - len(b'{"content":""}'))}

    assert transport.post("/chat/completions", payload) == {"ok": True}


def test_request_over_one_mibibyte_is_rejected_before_network(monkeypatch):
    def network_must_not_be_called(request, timeout):
        raise AssertionError("oversized request reached the network")

    monkeypatch.setattr("urllib.request.urlopen", network_must_not_be_called)
    transport = HttpTransport("https://example.test/v1", "test-key")
    payload = {"content": "x" * (MAX_REQUEST_BYTES - len(b'{"content":""}') + 1)}

    with pytest.raises(RequestTooLargeError, match="1 MiB"):
        transport.post("/chat/completions", payload)


def test_request_size_limit_counts_utf8_bytes(monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout: pytest.fail("oversized request reached the network"),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")
    overhead = len(b'{"content":""}')
    payload = {"content": "é" * ((MAX_REQUEST_BYTES - overhead) // 2 + 1)}

    with pytest.raises(RequestTooLargeError):
        transport.post("/chat/completions", payload)


@pytest.mark.parametrize(
    "payload",
    [
        {"value": float("nan")},
        {"value": object()},
    ],
)
def test_non_json_request_payloads_are_rejected_before_network(monkeypatch, payload):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout: pytest.fail("invalid request reached the network"),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")

    with pytest.raises(RequestValidationError, match="valid JSON"):
        transport.post("/chat/completions", payload)
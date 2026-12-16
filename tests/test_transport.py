import io
import json
import urllib.error
import urllib.request

import pytest

from llm_resilience.transport import (
    HttpStatusError,
    HttpTransport,
    InvalidResponseError,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    RequestTooLargeError,
    RequestValidationError,
    ResponseTooLargeError,
    TransportNetworkError,
    TransportTimeoutError,
    _HTTPSOnlyRedirectHandler,
)


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self, size: int = -1) -> bytes:
        return self.body if size < 0 else self.body[:size]


def test_post_returns_json_object_and_sends_auth(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse(b'{"choices": []}')

    monkeypatch.setattr("llm_resilience.transport._open_url", fake_urlopen)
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

    monkeypatch.setattr("llm_resilience.transport._open_url", fake_urlopen)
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

    monkeypatch.setattr("llm_resilience.transport._open_url", fake_urlopen)
    transport = HttpTransport("https://example.test/v1", "test-key")

    with pytest.raises(error_type):
        transport.post("/chat/completions", {})


@pytest.mark.parametrize("body", [b"not json", b"[]", b"\xff"])
def test_invalid_response_bodies_are_classified(monkeypatch, body):
    monkeypatch.setattr(
        "llm_resilience.transport._open_url",
        lambda request, timeout: FakeResponse(body),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")

    with pytest.raises(InvalidResponseError):
        transport.post("/chat/completions", {})


def test_request_at_one_mibibyte_is_accepted(monkeypatch):
    monkeypatch.setattr(
        "llm_resilience.transport._open_url",
        lambda request, timeout: FakeResponse(b'{"ok": true}'),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")
    payload = {"content": "x" * (MAX_REQUEST_BYTES - len(b'{"content":""}'))}

    assert transport.post("/chat/completions", payload) == {"ok": True}


def test_request_over_one_mibibyte_is_rejected_before_network(monkeypatch):
    def network_must_not_be_called(request, timeout):
        raise AssertionError("oversized request reached the network")

    monkeypatch.setattr(
        "llm_resilience.transport._open_url", network_must_not_be_called
    )
    transport = HttpTransport("https://example.test/v1", "test-key")
    payload = {"content": "x" * (MAX_REQUEST_BYTES - len(b'{"content":""}') + 1)}

    with pytest.raises(RequestTooLargeError, match="1 MiB"):
        transport.post("/chat/completions", payload)


def test_request_size_limit_counts_utf8_bytes(monkeypatch):
    monkeypatch.setattr(
        "llm_resilience.transport._open_url",
        lambda request, timeout: pytest.fail("oversized request reached the network"),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")
    overhead = len(b'{"content":""}')
    payload = {"content": "é" * ((MAX_REQUEST_BYTES - overhead) // 2 + 1)}

    with pytest.raises(RequestTooLargeError):
        transport.post("/chat/completions", payload)


def test_http_base_url_is_rejected_before_credentials_can_be_sent(monkeypatch):
    def network_must_not_be_called(request, timeout):
        raise AssertionError("invalid base URL reached the network")

    monkeypatch.setattr(
        "llm_resilience.transport._open_url", network_must_not_be_called
    )
    for base_url in (
        "http://example.test/v1",
        "https://user:password@example.test/v1",
        "https://example.test/v1?token=secret",
        "https://example.test/v1#fragment",
        "https://[::1",
        "/relative/path",
        None,
    ):
        with pytest.raises(RequestValidationError, match="base_url"):
            HttpTransport(base_url, "test-key")


def test_redirects_cannot_downgrade_or_forward_credentials_to_another_origin():
    request = urllib.request.Request(
        "https://provider.example/v1/chat/completions",
        data=b"{}",
        headers={"Authorization": "Bearer test-key"},
        method="POST",
    )

    for destination in (
        "http://provider.example/v1/chat/completions",
        "https://attacker.example/v1/chat/completions",
        "https://user:password@provider.example/v1/chat/completions",
    ):
        with pytest.raises(urllib.error.HTTPError, match="redirect"):
            _HTTPSOnlyRedirectHandler().redirect_request(
                request, None, 302, "Found", {}, destination
            )


def test_same_origin_https_redirect_is_allowed():
    request = urllib.request.Request(
        "https://provider.example/v1/chat/completions",
        data=b"{}",
        headers={"Authorization": "Bearer test-key"},
        method="POST",
    )

    redirected = _HTTPSOnlyRedirectHandler().redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://provider.example/v1/redirected",
    )

    assert redirected is not None
    assert redirected.full_url == "https://provider.example/v1/redirected"
    assert redirected.get_header("Authorization") == "Bearer test-key"


def test_response_at_one_mibibyte_is_accepted(monkeypatch):
    prefix = b'{"value":"'
    suffix = b'"}'
    body = prefix + b"x" * (MAX_RESPONSE_BYTES - len(prefix) - len(suffix)) + suffix
    monkeypatch.setattr(
        "llm_resilience.transport._open_url",
        lambda request, timeout: FakeResponse(body),
    )

    result = HttpTransport("https://example.test/v1", "test-key").post(
        "/chat/completions", {}
    )

    assert len(result["value"]) == MAX_RESPONSE_BYTES - len(prefix) - len(suffix)


def test_response_over_one_mibibyte_is_rejected(monkeypatch):
    body = b'{"value":"' + b"x" * MAX_RESPONSE_BYTES + b'"}'
    monkeypatch.setattr(
        "llm_resilience.transport._open_url",
        lambda request, timeout: FakeResponse(body),
    )

    with pytest.raises(ResponseTooLargeError, match="1 MiB"):
        HttpTransport("https://example.test/v1", "test-key").post(
            "/chat/completions", {}
        )


@pytest.mark.parametrize(
    "payload",
    [
        {"value": float("nan")},
        {"value": object()},
    ],
)
def test_non_json_request_payloads_are_rejected_before_network(monkeypatch, payload):
    monkeypatch.setattr(
        "llm_resilience.transport._open_url",
        lambda request, timeout: pytest.fail("invalid request reached the network"),
    )
    transport = HttpTransport("https://example.test/v1", "test-key")

    with pytest.raises(RequestValidationError, match="valid JSON"):
        transport.post("/chat/completions", payload)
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
    _HTTPSOnlyRedirectHandler,
    TransportNetworkError,
    TransportTimeoutError,
)
from llm_resilience.anthropic_transport import AnthropicMessagesTransport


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


@pytest.mark.parametrize(
    ("timeout", "expected_timeout"),
    [(1.5, 1.5), (5, 5)],
)
def test_http_transport_accepts_explicit_positive_timeout(
    monkeypatch, timeout, expected_timeout
):
    observed = {}

    def fake_urlopen(request, timeout):
        observed["timeout"] = timeout
        return FakeResponse(b'{"ok": true}')

    monkeypatch.setattr("llm_resilience.transport._open_url", fake_urlopen)
    HttpTransport("https://example.test/v1", "test-key", timeout=timeout).post(
        "/chat/completions", {}
    )

    assert observed["timeout"] == expected_timeout


@pytest.mark.parametrize(
    "timeout", [0, -1, True, float("inf"), float("nan"), 10**400, "1"]
)
def test_http_transport_rejects_invalid_timeout(timeout):
    with pytest.raises(RequestValidationError, match="timeout"):
        HttpTransport("https://example.test/v1", "test-key", timeout=timeout)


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


@pytest.mark.parametrize(
    ("transport_factory", "module"),
    [
        (
            lambda: HttpTransport("https://example.test/v1", "test-key"),
            "llm_resilience.transport",
        ),
        (
            lambda: AnthropicMessagesTransport("https://example.test", "test-key"),
            "llm_resilience.anthropic_transport",
        ),
    ],
)
@pytest.mark.parametrize(
    ("reason", "error_type"),
    [
        (TimeoutError("timed out"), TransportTimeoutError),
        (OSError("connection failed"), TransportNetworkError),
    ],
)
def test_both_transports_normalize_injected_network_failures(
    monkeypatch, transport_factory, module, reason, error_type
):
    def fake_urlopen(request, timeout):
        raise urllib.error.URLError(reason)

    monkeypatch.setattr(f"{module}._open_url", fake_urlopen)
    transport = transport_factory()
    path = "/v1/messages" if "anthropic" in module else "/chat/completions"

    with pytest.raises(error_type):
        transport.post(path, {})


@pytest.mark.parametrize(
    ("transport_factory", "module", "path"),
    [
        (
            lambda: HttpTransport("https://example.test/v1", "test-key"),
            "llm_resilience.transport",
            "/chat/completions",
        ),
        (
            lambda: AnthropicMessagesTransport("https://example.test", "test-key"),
            "llm_resilience.anthropic_transport",
            "/v1/messages",
        ),
    ],
)
@pytest.mark.parametrize("status_code", [400, 429, 503])
def test_both_transports_preserve_permanent_and_transient_status(
    monkeypatch, transport_factory, module, path, status_code
):
    def fake_urlopen(request, timeout):
        raise urllib.error.HTTPError(
            request.full_url, status_code, "provider error", hdrs=None, fp=None
        )

    monkeypatch.setattr(f"{module}._open_url", fake_urlopen)
    transport = transport_factory()

    with pytest.raises(HttpStatusError) as error:
        transport.post(path, {})

    assert error.value.status_code == status_code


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
    assert redirected.get_method() == "GET"
    assert redirected.data is None


@pytest.mark.parametrize("status_code", [307, 308])
def test_same_origin_post_preserving_redirects_are_not_followed(status_code):
    request = urllib.request.Request(
        "https://provider.example/v1/chat/completions",
        data=b"{}",
        headers={"Authorization": "Bearer test-key"},
        method="POST",
    )

    with pytest.raises(urllib.error.HTTPError) as error:
        _HTTPSOnlyRedirectHandler().redirect_request(
            request,
            None,
            status_code,
            "Found",
            {},
            "https://provider.example/v1/redirected",
        )

    assert error.value.code == status_code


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


def test_anthropic_transport_uses_messages_path_and_api_headers(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["api_key"] = request.get_header("X-api-key")
        captured["api_version"] = request.get_header("Anthropic-version")
        captured["content_type"] = request.get_header("Content-type")
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse(
            b'{"content":[{"type":"text","text":"ok"}],"stop_reason":"end_turn"}'
        )

    monkeypatch.setattr("llm_resilience.anthropic_transport._open_url", fake_urlopen)
    transport = AnthropicMessagesTransport(
        "https://api.example.test",
        "test-key",
        api_version="test-version",
    )

    result = transport.post(
        "/v1/messages",
        {"model": "test", "messages": [{"role": "user", "content": "Hi"}]},
    )

    assert result["stop_reason"] == "end_turn"
    assert captured == {
        "url": "https://api.example.test/v1/messages",
        "api_key": "test-key",
        "api_version": "test-version",
        "content_type": "application/json",
        "payload": {
            "model": "test",
            "messages": [{"role": "user", "content": "Hi"}],
        },
        "timeout": 30,
    }


def test_anthropic_transport_accepts_explicit_timeout(monkeypatch):
    observed = {}

    def fake_urlopen(request, timeout):
        observed["timeout"] = timeout
        return FakeResponse(b'{"content":[{"type":"text","text":"ok"}]}')

    monkeypatch.setattr("llm_resilience.anthropic_transport._open_url", fake_urlopen)
    AnthropicMessagesTransport(
        "https://api.example.test",
        "test-key",
        timeout=2.5,
    ).post("/v1/messages", {})

    assert observed["timeout"] == 2.5


@pytest.mark.parametrize(
    "timeout", [0, -1, True, float("inf"), float("nan"), 10**400, "1"]
)
def test_anthropic_transport_rejects_invalid_timeout(timeout):
    with pytest.raises(RequestValidationError, match="timeout"):
        AnthropicMessagesTransport(
            "https://api.example.test",
            "test-key",
            timeout=timeout,
        )

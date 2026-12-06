import io
import json
import urllib.error

import pytest

from llm_resilience.transport import (
    HttpStatusError,
    HttpTransport,
    InvalidResponseError,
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
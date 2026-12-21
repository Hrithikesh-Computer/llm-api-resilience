from contextlib import contextmanager

import pytest

from llm_resilience.observability import InstrumentedTransport
from llm_resilience.transport import HttpStatusError


class FakeSpan:
    def __init__(self):
        self.attributes = {}

    def set_attribute(self, key, value):
        self.attributes[key] = value


class FakeTracer:
    def __init__(self):
        self.spans = []

    @contextmanager
    def start_as_current_span(self, name):
        span = FakeSpan()
        self.spans.append((name, span))
        yield span


class FakeTransport:
    def __init__(self, result=None, error=None):
        self.result = result or {"ok": True}
        self.error = error
        self.calls = 0

    def post(self, url, payload):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def test_instrumented_transport_records_low_cardinality_success_without_payload():
    tracer = FakeTracer()
    delegate = FakeTransport()
    transport = InstrumentedTransport(
        delegate, tracer, provider="anthropic", operation="chat"
    )

    result = transport.post(
        "/v1/messages",
        {"model": "private-model-alias", "messages": [{"role": "user", "content": "secret prompt"}]},
    )

    name, span = tracer.spans[0]
    assert result == {"ok": True}
    assert delegate.calls == 1
    assert name == "gen_ai.client.request"
    assert span.attributes["gen_ai.system"] == "anthropic"
    assert span.attributes["gen_ai.operation.name"] == "chat"
    assert span.attributes["error"] is False
    assert span.attributes["gen_ai.request.duration_ms"] >= 0
    assert "secret prompt" not in repr(span.attributes)
    assert "private-model-alias" not in repr(span.attributes)
    assert "/v1/messages" not in repr(span.attributes)


def test_instrumented_transport_records_safe_error_metadata_and_reraises():
    tracer = FakeTracer()
    delegate = FakeTransport(error=HttpStatusError(429))
    transport = InstrumentedTransport(delegate, tracer, provider="openai")

    with pytest.raises(HttpStatusError):
        transport.post("/chat/completions", {"messages": [{"content": "private"}]})

    span = tracer.spans[0][1]
    assert span.attributes["error"] is True
    assert span.attributes["error.type"] == "HttpStatusError"
    assert span.attributes["http.response.status_code"] == 429
    assert "private" not in repr(span.attributes)


def test_instrumented_transport_validates_provider_and_tracer():
    with pytest.raises(ValueError, match="provider"):
        InstrumentedTransport(FakeTransport(), FakeTracer(), provider=" ")
    with pytest.raises(TypeError, match="tracer"):
        InstrumentedTransport(FakeTransport(), object(), provider="test")

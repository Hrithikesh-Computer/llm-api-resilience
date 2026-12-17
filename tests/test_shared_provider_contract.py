import pytest
import logging

from llm_resilience.anthropic_adapter import AnthropicMessagesAdapter
from llm_resilience.fake_transport import FakeTransport
from llm_resilience.gomodel_adapter import GoModelCompatibilityAdapter
from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.litellm_adapter import LiteLLMCompatibilityAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import (
    HttpStatusError,
    InvalidResponseError,
    ResponseTooLargeError,
    TransportNetworkError,
    TransportTimeoutError,
    is_retryable_error,
)
from llm_resilience.types import CanonicalRequest, RequestValidationError


REGISTRY = "config/capabilities.json"


class OpenAICompatibleContractTransport(FakeTransport):
    def post(self, url, payload):
        self.calls.append({"url": url, "payload": payload})
        return {
            "choices": [
                {"message": {"content": "shared response"}, "finish_reason": "stop"}
            ],
            "usage": {
                "prompt_tokens": 11,
                "completion_tokens": 3,
                "total_tokens": 14,
            },
        }


class AnthropicContractTransport(FakeTransport):
    def post(self, url, payload):
        self.calls.append({"url": url, "payload": payload})
        return {
            "content": [
                {"type": "text", "text": "shared "},
                {"type": "text", "text": "response"},
            ],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 11, "output_tokens": 3},
        }


class RaisingTransport(FakeTransport):
    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    def post(self, url, payload):
        self.calls.append({"url": url, "payload": payload})
        raise self.error


PROVIDER_CASES = [
    pytest.param(
        InHouseChatAdapter,
        OpenAICompatibleContractTransport,
        "standard",
        {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14},
        "stop",
        id="inhouse-openai",
    ),
    pytest.param(
        LiteLLMCompatibilityAdapter,
        OpenAICompatibleContractTransport,
        "standard",
        {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14},
        "stop",
        id="litellm-compatible",
    ),
    pytest.param(
        GoModelCompatibilityAdapter,
        OpenAICompatibleContractTransport,
        "standard",
        {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14},
        "stop",
        id="gomodel-compatible",
    ),
    pytest.param(
        AnthropicMessagesAdapter,
        AnthropicContractTransport,
        "anthropic",
        {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14},
        "stop",
        id="anthropic-messages",
    ),
]


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "expected_usage", "expected_finish"),
    PROVIDER_CASES,
)
def test_shared_canonical_contract_across_provider_adapters(
    adapter_type,
    transport_type,
    alias,
    expected_usage,
    expected_finish,
):
    transport = transport_type()
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)

    response = client.generate(
        CanonicalRequest(
            messages=[{"role": "user", "content": "Hello"}],
            max_output_tokens=64,
            creativity=0.2,
            trace_id="shared-contract",
        )
    )

    assert response.text == "shared response"
    assert response.finish_reason == expected_finish
    assert response.elapsed_ms is not None
    assert response.usage == expected_usage


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "_usage", "_finish"),
    PROVIDER_CASES,
)
@pytest.mark.parametrize(
    "messages",
    [
        pytest.param(None, id="missing-messages"),
        pytest.param([], id="empty-messages"),
        pytest.param([{"role": "tool", "content": "result"}], id="invalid-role"),
        pytest.param([{"role": "user", "content": 123}], id="invalid-content"),
    ],
)
def test_shared_invalid_and_missing_inputs(
    adapter_type,
    transport_type,
    alias,
    _usage,
    _finish,
    messages,
):
    transport = transport_type()
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)

    with pytest.raises(RequestValidationError):
        client.generate(CanonicalRequest(messages=messages))

    assert transport.calls == []


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "_usage", "_finish"),
    PROVIDER_CASES,
)
@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("max_output_tokens", 0, id="non-positive-max-output"),
        pytest.param("max_output_tokens", True, id="boolean-max-output"),
        pytest.param("creativity", -0.1, id="negative-creativity"),
        pytest.param("creativity", float("inf"), id="infinite-creativity"),
        pytest.param("reasoning_effort", "extreme", id="invalid-reasoning"),
        pytest.param("json_schema", [], id="invalid-json-schema"),
        pytest.param("vendor_options", [], id="invalid-vendor-options"),
    ],
)
def test_shared_invalid_optional_inputs(
    adapter_type,
    transport_type,
    alias,
    _usage,
    _finish,
    field,
    value,
):
    transport = transport_type()
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)
    request = CanonicalRequest(
        messages=[{"role": "user", "content": "Hello"}],
        **{field: value},
    )

    with pytest.raises(RequestValidationError):
        client.generate(request)

    assert transport.calls == []


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "_usage", "_finish"),
    PROVIDER_CASES,
)
def test_shared_provider_specific_parameters_are_blocked(
    adapter_type,
    transport_type,
    alias,
    _usage,
    _finish,
):
    transport = transport_type()
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)

    payload = client.translate(
        CanonicalRequest(
            messages=[{"role": "user", "content": "Hello"}],
            vendor_options={
                "model": "injected-model",
                "messages": [],
                "tools": [{"name": "not_authorized"}],
                "reasoning_effort": "high",
                "unsupported_vendor_probe": True,
            },
        )
    )

    assert "tools" not in payload
    assert "reasoning_effort" not in payload
    assert "unsupported_vendor_probe" not in payload


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "_usage", "_finish"),
    PROVIDER_CASES,
)
def test_shared_usage_and_missing_usage_metadata(
    adapter_type,
    transport_type,
    alias,
    _usage,
    _finish,
):
    class MissingUsageTransport(transport_type):
        def post(self, url, payload):
            if adapter_type is AnthropicMessagesAdapter:
                return {
                    "content": [{"type": "text", "text": "ok"}],
                    "stop_reason": None,
                }
            return {
                "choices": [{"message": {"content": "ok"}, "finish_reason": None}],
            }

    transport = MissingUsageTransport()
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)
    response = client.generate(
        CanonicalRequest(messages=[{"role": "user", "content": "Hello"}])
    )

    assert response.text == "ok"
    assert response.finish_reason is None
    assert response.usage == {}


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "_usage", "_finish"),
    PROVIDER_CASES,
)
@pytest.mark.parametrize(
    "error",
    [
        pytest.param(HttpStatusError(400), id="http-400"),
        pytest.param(HttpStatusError(401), id="http-401"),
        pytest.param(HttpStatusError(429), id="http-429"),
        pytest.param(HttpStatusError(503), id="http-503"),
        pytest.param(TransportTimeoutError("timeout"), id="timeout"),
        pytest.param(TransportNetworkError("network"), id="network"),
        pytest.param(InvalidResponseError("malformed"), id="malformed"),
        pytest.param(ResponseTooLargeError("large"), id="too-large"),
    ],
)
def test_shared_error_normalization(
    adapter_type,
    transport_type,
    alias,
    _usage,
    _finish,
    error,
):
    transport = RaisingTransport(error)
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)

    with pytest.raises(type(error)):
        client.generate(
            CanonicalRequest(messages=[{"role": "user", "content": "Hello"}])
        )
    assert len(transport.calls) == 1


@pytest.mark.parametrize(
    ("adapter_type", "alias", "error"),
    [
        pytest.param(
            InHouseChatAdapter, "standard", HttpStatusError(429), id="rate-limit"
        ),
        pytest.param(
            InHouseChatAdapter, "standard", HttpStatusError(503), id="server-error"
        ),
        pytest.param(
            AnthropicMessagesAdapter,
            "anthropic",
            TransportTimeoutError("timeout"),
            id="anthropic-timeout",
        ),
    ],
)
def test_transient_failure_is_propagated_without_duplicate_generation(
    adapter_type,
    alias,
    error,
    caplog,
):
    transport = RaisingTransport(error)
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)

    with caplog.at_level(logging.INFO, logger="llm_resilience"):
        with pytest.raises(type(error)):
            client.generate(
                CanonicalRequest(
                    messages=[{"role": "user", "content": "private prompt"}],
                    trace_id="failed-trace",
                )
            )

    assert len(transport.calls) == 1
    assert '"event": "llm_request_failed"' in caplog.text
    assert '"error_type":' in caplog.text
    assert "private prompt" not in caplog.text


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "_usage", "_finish"),
    PROVIDER_CASES,
)
def test_malformed_provider_response_is_logged_and_not_retried(
    adapter_type,
    transport_type,
    alias,
    _usage,
    _finish,
    caplog,
):
    class MalformedTransport(transport_type):
        def post(self, url, payload):
            self.calls.append({"url": url, "payload": payload})
            if adapter_type is AnthropicMessagesAdapter:
                return {"content": []}
            return {"choices": []}

    transport = MalformedTransport()
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)

    with caplog.at_level(logging.INFO, logger="llm_resilience"):
        with pytest.raises(InvalidResponseError):
            client.generate(
                CanonicalRequest(
                    messages=[{"role": "user", "content": "Hello"}],
                    trace_id="malformed-trace",
                )
            )

    assert len(transport.calls) == 1
    assert '"event": "llm_request_failed"' in caplog.text
    assert '"error_type": "InvalidResponseError"' in caplog.text


@pytest.mark.parametrize(
    ("adapter_type", "transport_type", "alias", "_usage", "_finish"),
    PROVIDER_CASES,
)
@pytest.mark.parametrize(
    "malformed_response",
    [
        pytest.param({}, id="missing-provider-fields"),
        pytest.param({"choices": []}, id="openai-empty-choices"),
        pytest.param({"content": []}, id="anthropic-empty-content"),
        pytest.param({"choices": [{"message": {"content": None}}]}, id="invalid-text"),
        pytest.param(
            {"content": [{"type": "text", "text": None}]}, id="invalid-block-text"
        ),
    ],
)
def test_shared_malformed_provider_responses(
    adapter_type,
    transport_type,
    alias,
    _usage,
    _finish,
    malformed_response,
):
    class MalformedTransport(FakeTransport):
        def post(self, url, payload):
            self.calls.append({"url": url, "payload": payload})
            return malformed_response

    transport = MalformedTransport()
    client = adapter_type(transport, CapabilityRegistry(REGISTRY), alias)

    with pytest.raises(InvalidResponseError):
        client.generate(
            CanonicalRequest(messages=[{"role": "user", "content": "Hello"}])
        )


@pytest.mark.parametrize(
    ("stop_reason", "expected_finish"),
    [
        pytest.param("end_turn", "stop", id="stop"),
        pytest.param("stop_sequence", "stop", id="stop-sequence"),
        pytest.param("max_tokens", "length", id="length"),
        pytest.param("tool_use", "tool_calls", id="tool-call"),
        pytest.param("pause_turn", "pause", id="pause"),
        pytest.param("refusal", "refusal", id="refusal"),
    ],
)
def test_anthropic_finish_reason_mappings_are_explicit(
    stop_reason,
    expected_finish,
):
    class FinishTransport(FakeTransport):
        def post(self, url, payload):
            self.calls.append({"url": url, "payload": payload})
            return {
                "content": [{"type": "text", "text": "ok"}],
                "stop_reason": stop_reason,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            }

    client = AnthropicMessagesAdapter(
        FinishTransport(), CapabilityRegistry(REGISTRY), "anthropic"
    )
    response = client.generate(
        CanonicalRequest(messages=[{"role": "user", "content": "Hello"}])
    )

    assert response.finish_reason == expected_finish


@pytest.mark.parametrize(
    ("error", "retryable"),
    [
        pytest.param(HttpStatusError(400), False, id="http-400"),
        pytest.param(HttpStatusError(401), False, id="http-401"),
        pytest.param(HttpStatusError(404), False, id="http-404"),
        pytest.param(HttpStatusError(408), True, id="http-408"),
        pytest.param(HttpStatusError(429), True, id="http-429"),
        pytest.param(HttpStatusError(500), True, id="http-500"),
        pytest.param(HttpStatusError(503), True, id="http-503"),
        pytest.param(TransportTimeoutError("timeout"), True, id="timeout"),
        pytest.param(TransportNetworkError("network"), True, id="network"),
        pytest.param(InvalidResponseError("malformed"), False, id="malformed"),
        pytest.param(ResponseTooLargeError("large"), False, id="too-large"),
    ],
)
def test_shared_retryability_contract(error, retryable):
    assert is_retryable_error(error) is retryable


def test_anthropic_request_translation_separates_system_and_messages():
    transport = AnthropicContractTransport()
    client = AnthropicMessagesAdapter(
        transport, CapabilityRegistry(REGISTRY), "anthropic"
    )

    payload = client.translate(
        CanonicalRequest(
            messages=[
                {"role": "system", "content": "Answer briefly."},
                {"role": "developer", "content": "Use plain text."},
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi"},
            ],
            max_output_tokens=64,
            creativity=0.2,
            reasoning_effort="high",
            json_schema={"type": "object"},
            vendor_options={"tools": [{"name": "ignored"}], "top_k": 8},
        )
    )

    assert payload["model"] == "anthropic-claude-standard"
    assert payload["max_tokens"] == 64
    assert payload["temperature"] == 0.2
    assert payload["system"] == "Answer briefly.\nUse plain text."
    assert payload["messages"] == [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi"},
    ]
    assert "reasoning_effort" not in payload
    assert "output_format" not in payload
    assert "tools" not in payload
    assert "top_k" not in payload


def test_anthropic_adapter_drops_out_of_range_creativity():
    transport = AnthropicContractTransport()
    client = AnthropicMessagesAdapter(
        transport, CapabilityRegistry(REGISTRY), "anthropic"
    )

    payload = client.translate(
        CanonicalRequest(
            messages=[{"role": "user", "content": "Hello"}],
            creativity=1.5,
        )
    )

    assert "temperature" not in payload


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"content": []},
        {"content": [None]},
        {"content": [{"type": "text", "text": None}]},
        {"content": "ok"},
    ],
)
def test_anthropic_malformed_responses_are_rejected(response):
    class MalformedTransport(FakeTransport):
        def post(self, url, payload):
            self.calls.append({"url": url, "payload": payload})
            return response

    client = AnthropicMessagesAdapter(
        MalformedTransport(), CapabilityRegistry(REGISTRY), "anthropic"
    )

    with pytest.raises(InvalidResponseError):
        client.generate(
            CanonicalRequest(messages=[{"role": "user", "content": "Hello"}])
        )

import time
from typing import Any

from .logging import parameter_event, structured_event, transport_failure_event
from .policy import CapabilityRegistry
from .port import LLMClient
from .transport import (
    InvalidResponseError,
    Transport,
    TransportError,
    validate_payload_size,
)
from .types import CanonicalRequest, CanonicalResponse, validate_request


RESERVED_PAYLOAD_KEYS = frozenset(
    {
        "model",
        "messages",
        "max_completion_tokens",
        "temperature",
        "reasoning_effort",
        "response_format",
        "tools",
        "tool_choice",
        "functions",
        "function_call",
        "parallel_tool_calls",
    }
)


class InHouseChatAdapter(LLMClient):
    def __init__(
        self,
        transport: Transport,
        registry: CapabilityRegistry,
        alias: str,
    ) -> None:
        self.transport = transport
        self.registry = registry
        self.alias = alias

    def translate(self, request: CanonicalRequest) -> dict[str, Any]:
        validate_request(request)
        model = self.registry.resolve_model(self.alias)
        payload: dict[str, Any] = {
            "model": model,
            "messages": request.messages,
        }

        parameters = (
            ("max_output_tokens", "max_completion_tokens", "max_completion_tokens", request.max_output_tokens),
            ("creativity", "temperature", "temperature", request.creativity),
            ("reasoning_effort", "reasoning_effort", "reasoning_effort", request.reasoning_effort),
        )
        for canonical_name, capability_name, payload_name, value in parameters:
            if value is None:
                continue
            if self.registry.supports(self.alias, capability_name):
                payload[payload_name] = value
            else:
                parameter_event(self.alias, model, "dropped", canonical_name)

        if request.json_schema is not None:
            if self.registry.supports(self.alias, "response_format"):
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": request.json_schema,
                }
            else:
                parameter_event(self.alias, model, "dropped", "json_schema")

        for key, value in request.vendor_options.items():
            if key in RESERVED_PAYLOAD_KEYS or not self.registry.supports(self.alias, key):
                parameter_event(self.alias, model, "dropped", key)
                continue
            payload[key] = value
            parameter_event(self.alias, model, "passthrough", key)

        validate_payload_size(payload)
        return payload

    def generate(self, request: CanonicalRequest) -> CanonicalResponse:
        trace_id = structured_event("llm_request_started", request.trace_id)
        payload = self.translate(request)
        started = time.monotonic()
        try:
            raw = self.transport.post("/chat/completions", payload)
            elapsed_ms = round((time.monotonic() - started) * 1000)
            return self._normalize_response(raw, trace_id, elapsed_ms)
        except TransportError as error:
            transport_failure_event(trace_id, error)
            raise

    def _normalize_response(
        self, raw: dict[str, Any], trace_id: str, elapsed_ms: int
    ) -> CanonicalResponse:
        choices = raw.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise InvalidResponseError("LLM provider response must contain a choice")
        choice = choices[0]
        message = choice.get("message")
        if not isinstance(message, dict):
            raise InvalidResponseError("LLM provider choice must contain a message object")
        text = message.get("content")
        if not isinstance(text, str):
            raise InvalidResponseError("LLM provider message content must be a string")
        finish_reason = choice.get("finish_reason")
        if finish_reason is not None and not isinstance(finish_reason, str):
            raise InvalidResponseError("LLM provider finish reason must be a string or null")
        usage_raw = raw.get("usage", {})
        usage: dict[str, int] = {}
        if isinstance(usage_raw, dict):
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                value = usage_raw.get(key)
                if isinstance(value, int) and not isinstance(value, bool):
                    usage[key] = value
        structured_event(
            "llm_request_completed",
            trace_id,
            alias=self.alias,
            elapsed_ms=elapsed_ms,
            finish_reason=finish_reason,
            usage=usage,
        )
        return CanonicalResponse(
            text=text,
            finish_reason=finish_reason,
            raw=raw,
            usage=usage,
            elapsed_ms=elapsed_ms,
        )

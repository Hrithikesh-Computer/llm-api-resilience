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


ANTHROPIC_RESERVED_PAYLOAD_KEYS = frozenset(
    {
        "model",
        "messages",
        "system",
        "max_tokens",
        "temperature",
        "reasoning_effort",
        "thinking",
        "output_format",
        "tools",
        "tool_choice",
        "tool_use",
    }
)


def _anthropic_finish_reason(stop_reason: Any) -> str | None:
    if stop_reason is None:
        return None
    if not isinstance(stop_reason, str):
        raise InvalidResponseError(
            "Anthropic provider stop_reason must be a string or null"
        )
    mapping = {
        "end_turn": "stop",
        "stop_sequence": "stop",
        "max_tokens": "length",
        "tool_use": "tool_calls",
        "pause_turn": "pause",
        "refusal": "refusal",
    }
    return mapping.get(stop_reason, stop_reason)


class AnthropicMessagesAdapter(LLMClient):
    """Translate the canonical chat contract to Anthropic Messages payloads."""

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
        profile = self.registry.model_profile(self.alias)
        if profile.get("surface") != "messages":
            raise ValueError(
                f"Model profile {model!r} does not use the Anthropic Messages surface"
            )

        system_parts: list[str] = []
        messages: list[dict[str, str]] = []
        for message in request.messages:
            role = message["role"]
            content = message["content"]
            if role in {"system", "developer"}:
                system_parts.append(content)
            else:
                messages.append({"role": role, "content": content})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
        }
        if system_parts:
            payload["system"] = "\n".join(system_parts)

        max_tokens: Any
        if request.max_output_tokens is not None:
            max_tokens = request.max_output_tokens
        else:
            max_tokens = profile.get("default_max_tokens")

        if max_tokens is not None and self.registry.supports(self.alias, "max_tokens"):
            payload["max_tokens"] = max_tokens
        elif max_tokens is not None:
            parameter_event(self.alias, model, "dropped", "max_output_tokens")

        if request.creativity is not None:
            if (
                self.registry.supports(self.alias, "temperature")
                and 0 <= request.creativity <= 1
            ):
                payload["temperature"] = request.creativity
            else:
                parameter_event(self.alias, model, "dropped", "creativity")

        if request.reasoning_effort is not None:
            parameter_event(self.alias, model, "dropped", "reasoning_effort")

        if request.json_schema is not None:
            parameter_event(self.alias, model, "dropped", "json_schema")

        for key, value in request.vendor_options.items():
            if (
                key in ANTHROPIC_RESERVED_PAYLOAD_KEYS
                or not self.registry.supports(self.alias, key)
            ):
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
            raw = self.transport.post("/v1/messages", payload)
            elapsed_ms = round((time.monotonic() - started) * 1000)
            return self._normalize_response(raw, trace_id, elapsed_ms)
        except TransportError as error:
            transport_failure_event(trace_id, error)
            raise

    def _normalize_response(
        self, raw: dict[str, Any], trace_id: str, elapsed_ms: int
    ) -> CanonicalResponse:
        content = raw.get("content")
        if not isinstance(content, list) or not content:
            raise InvalidResponseError(
                "Anthropic provider response must contain content"
            )

        text_parts: list[str] = []
        for block in content:
            if not isinstance(block, dict):
                raise InvalidResponseError(
                    "Anthropic provider content blocks must be objects"
                )
            block_type = block.get("type")
            if block_type == "text":
                text = block.get("text")
                if not isinstance(text, str):
                    raise InvalidResponseError(
                        "Anthropic text content must be a string"
                    )
                text_parts.append(text)
        if not text_parts:
            raise InvalidResponseError(
                "Anthropic provider response must contain text content"
            )

        text = "".join(text_parts)
        finish_reason = _anthropic_finish_reason(raw.get("stop_reason"))

        usage_raw = raw.get("usage", {})
        usage: dict[str, int] = {}
        if isinstance(usage_raw, dict):
            prompt_tokens = usage_raw.get("input_tokens")
            completion_tokens = usage_raw.get("output_tokens")
            if isinstance(prompt_tokens, int) and not isinstance(prompt_tokens, bool):
                usage["prompt_tokens"] = prompt_tokens
            if (
                isinstance(completion_tokens, int)
                and not isinstance(completion_tokens, bool)
            ):
                usage["completion_tokens"] = completion_tokens
            if "prompt_tokens" in usage and "completion_tokens" in usage:
                usage["total_tokens"] = (
                    usage["prompt_tokens"] + usage["completion_tokens"]
                )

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

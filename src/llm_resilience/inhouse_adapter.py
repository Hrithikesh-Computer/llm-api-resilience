from typing import Any

from .logging import parameter_event
from .policy import CapabilityRegistry
from .port import LLMClient
from .transport import Transport
from .types import CanonicalRequest, CanonicalResponse


RESERVED_PAYLOAD_KEYS = frozenset(
    {
        "model",
        "messages",
        "max_completion_tokens",
        "temperature",
        "reasoning_effort",
        "response_format",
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

        return payload

    def generate(self, request: CanonicalRequest) -> CanonicalResponse:
        payload = self.translate(request)
        raw = self.transport.post("/chat/completions", payload)
        choice = raw["choices"][0]
        message = choice.get("message", {})
        return CanonicalResponse(
            text=message.get("content", ""),
            finish_reason=choice.get("finish_reason"),
            raw=raw,
        )

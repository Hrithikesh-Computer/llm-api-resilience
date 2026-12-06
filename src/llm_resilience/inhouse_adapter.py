from typing import Any

from .logging import parameter_event
from .policy import CapabilityRegistry
from .port import LLMClient
from .transport import Transport
from .types import CanonicalRequest, CanonicalResponse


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

        if request.max_output_tokens is not None:
            if self.registry.supports(self.alias, "max_completion_tokens"):
                payload["max_completion_tokens"] = request.max_output_tokens
            else:
                parameter_event(self.alias, model, "dropped", "max_output_tokens")

        if request.creativity is not None:
            if self.registry.supports(self.alias, "temperature"):
                payload["temperature"] = request.creativity
            else:
                parameter_event(self.alias, model, "dropped", "temperature")

        if request.reasoning_effort is not None:
            if self.registry.supports(self.alias, "reasoning_effort"):
                payload["reasoning_effort"] = request.reasoning_effort
            else:
                parameter_event(self.alias, model, "dropped", "reasoning_effort")

        if request.json_schema is not None:
            if self.registry.supports(self.alias, "response_format"):
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": request.json_schema,
                }
            else:
                parameter_event(self.alias, model, "dropped", "json_schema")

        for key, value in request.vendor_options.items():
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

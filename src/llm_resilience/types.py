from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class CanonicalRequest:
    messages: list[dict[str, str]]
    max_output_tokens: int | None = None
    creativity: float | None = None
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    json_schema: dict[str, Any] | None = None
    vendor_options: dict[str, Any] = field(default_factory=dict)
    trace_id: str | None = None


@dataclass(frozen=True)
class CanonicalResponse:
    text: str
    finish_reason: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    usage: dict[str, int] = field(default_factory=dict)
    elapsed_ms: int | None = None
    cost_usd: float | None = None


class RequestValidationError(ValueError):
    """Raised when a canonical request does not meet the library contract."""


def validate_request(request: CanonicalRequest) -> None:
    if not isinstance(request, CanonicalRequest):
        raise RequestValidationError("request must be a CanonicalRequest")
    if not isinstance(request.messages, list) or not request.messages:
        raise RequestValidationError("messages must be a non-empty list")

    allowed_roles = {"system", "developer", "user", "assistant"}
    for index, message in enumerate(request.messages):
        if not isinstance(message, dict) or set(message) != {"role", "content"}:
            raise RequestValidationError(
                f"message {index} must contain only role and content"
            )
        role = message["role"]
        if not isinstance(role, str) or role not in allowed_roles:
            raise RequestValidationError(f"message {index} has an unsupported role")
        if not isinstance(message["content"], str):
            raise RequestValidationError(f"message {index} content must be a string")

    if request.max_output_tokens is not None and (
        isinstance(request.max_output_tokens, bool)
        or not isinstance(request.max_output_tokens, int)
        or request.max_output_tokens <= 0
    ):
        raise RequestValidationError("max_output_tokens must be a positive integer")
    if request.creativity is not None and (
        isinstance(request.creativity, bool)
        or not isinstance(request.creativity, (int, float))
        or not 0 <= request.creativity <= 2
    ):
        raise RequestValidationError("creativity must be a finite number from 0 to 2")
    if request.reasoning_effort is not None and (
        not isinstance(request.reasoning_effort, str)
        or request.reasoning_effort not in {"low", "medium", "high"}
    ):
        raise RequestValidationError(
            "reasoning_effort must be 'low', 'medium', or 'high'"
        )
    if request.json_schema is not None and not isinstance(request.json_schema, dict):
        raise RequestValidationError("json_schema must be an object")
    if not isinstance(request.vendor_options, dict):
        raise RequestValidationError("vendor_options must be an object")
    if request.trace_id is not None and not isinstance(request.trace_id, str):
        raise RequestValidationError("trace_id must be a string")

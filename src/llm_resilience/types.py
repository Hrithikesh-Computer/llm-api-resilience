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

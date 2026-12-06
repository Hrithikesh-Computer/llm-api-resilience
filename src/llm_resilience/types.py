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


@dataclass(frozen=True)
class CanonicalResponse:
    text: str
    finish_reason: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

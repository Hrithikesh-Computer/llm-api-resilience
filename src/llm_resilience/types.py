from dataclasses import dataclass, field
from typing import Any, Literal, Mapping, SupportsIndex


class FrozenList(list):
    """A list-compatible, deeply frozen container for canonical value objects."""

    def __init__(self, values: Any = ()) -> None:
        super().__init__(_freeze(value) for value in values)

    def append(self, value: Any) -> None:
        raise TypeError("FrozenList does not support mutation")

    def extend(self, values: Any) -> None:
        raise TypeError("FrozenList does not support mutation")

    def insert(self, index: SupportsIndex, value: Any) -> None:
        raise TypeError("FrozenList does not support mutation")

    def pop(self, index: SupportsIndex = -1) -> Any:
        raise TypeError("FrozenList does not support mutation")

    def remove(self, value: Any) -> None:
        raise TypeError("FrozenList does not support mutation")

    def clear(self) -> None:
        raise TypeError("FrozenList does not support mutation")

    def reverse(self) -> None:
        raise TypeError("FrozenList does not support mutation")

    def sort(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError("FrozenList does not support mutation")

    def __setitem__(self, key: Any, value: Any) -> None:
        raise TypeError("FrozenList does not support mutation")

    def __delitem__(self, key: Any) -> None:
        raise TypeError("FrozenList does not support mutation")

    def __iadd__(self, values: Any) -> Any:  # type: ignore[misc]
        raise TypeError("FrozenList does not support mutation")

    def __imul__(self, count: SupportsIndex) -> Any:  # type: ignore[override]
        raise TypeError("FrozenList does not support mutation")


class FrozenDict(dict):
    """A dict-compatible, deeply frozen container for canonical value objects."""

    def __init__(self, values: Mapping[Any, Any] | Any = ()) -> None:
        if hasattr(values, "items"):
            items = values.items()
        else:
            items = values
        super().__init__((_freeze(key), _freeze(value)) for key, value in items)

    def __setitem__(self, key: Any, value: Any) -> None:
        raise TypeError("FrozenDict does not support mutation")

    def __delitem__(self, key: Any) -> None:
        raise TypeError("FrozenDict does not support mutation")

    def clear(self) -> None:
        raise TypeError("FrozenDict does not support mutation")

    def pop(self, key: Any, default: Any = None) -> Any:
        raise TypeError("FrozenDict does not support mutation")

    def popitem(self) -> tuple[Any, Any]:
        raise TypeError("FrozenDict does not support mutation")

    def setdefault(self, key: Any, default: Any = None) -> Any:
        raise TypeError("FrozenDict does not support mutation")

    def update(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError("FrozenDict does not support mutation")

    def __ior__(self, other: Any) -> Any:  # type: ignore[misc]
        raise TypeError("FrozenDict does not support mutation")


def _freeze(value: Any) -> Any:
    if isinstance(value, FrozenDict):
        return FrozenDict(value)
    if isinstance(value, dict):
        return FrozenDict(value)
    if isinstance(value, FrozenList):
        return FrozenList(value)
    if isinstance(value, list):
        return FrozenList(value)
    if isinstance(value, tuple):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, set):
        return frozenset(_freeze(item) for item in value)
    if isinstance(value, frozenset):
        return frozenset(_freeze(item) for item in value)
    return value


def _freeze_hashable(value: Any) -> Any:
    if isinstance(value, dict):
        return frozenset(
            (_freeze_hashable(key), _freeze_hashable(item))
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_hashable(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze_hashable(item) for item in value)
    try:
        hash(value)
    except TypeError:
        return repr(value)
    return value


def _to_plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {_to_plain(key): _to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_plain(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return [_to_plain(item) for item in value]
    return value


@dataclass(frozen=True)
class CanonicalRequest:
    messages: list[dict[str, str]]
    max_output_tokens: int | None = None
    creativity: float | None = None
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    json_schema: dict[str, Any] | None = None
    vendor_options: dict[str, Any] = field(default_factory=dict)
    trace_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "messages", _freeze(self.messages))
        object.__setattr__(self, "json_schema", _freeze(self.json_schema))
        object.__setattr__(self, "vendor_options", _freeze(self.vendor_options))

    def __hash__(self) -> int:
        return hash(
            tuple(
                _freeze_hashable(getattr(self, field_name))
                for field_name in (
                    "messages",
                    "max_output_tokens",
                    "creativity",
                    "reasoning_effort",
                    "json_schema",
                    "vendor_options",
                    "trace_id",
                )
            )
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a plain, detached dictionary suitable for JSON serialization."""
        return _to_plain(
            {
                "messages": self.messages,
                "max_output_tokens": self.max_output_tokens,
                "creativity": self.creativity,
                "reasoning_effort": self.reasoning_effort,
                "json_schema": self.json_schema,
                "vendor_options": self.vendor_options,
                "trace_id": self.trace_id,
            }
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CanonicalRequest":
        if not isinstance(data, Mapping):
            raise TypeError("CanonicalRequest.from_dict requires a mapping")
        unknown = set(data) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(
                f"Unknown CanonicalRequest fields: {', '.join(sorted(unknown))}"
            )
        return cls(**dict(data))


@dataclass(frozen=True)
class CanonicalResponse:
    text: str
    finish_reason: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    usage: dict[str, int] = field(default_factory=dict)
    elapsed_ms: int | None = None
    cost_usd: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "raw", _freeze(self.raw))
        object.__setattr__(self, "usage", _freeze(self.usage))

    def __hash__(self) -> int:
        return hash(
            tuple(
                _freeze_hashable(getattr(self, field_name))
                for field_name in (
                    "text",
                    "finish_reason",
                    "raw",
                    "usage",
                    "elapsed_ms",
                    "cost_usd",
                )
            )
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a plain, detached dictionary suitable for JSON serialization."""
        return _to_plain(
            {
                "text": self.text,
                "finish_reason": self.finish_reason,
                "raw": self.raw,
                "usage": self.usage,
                "elapsed_ms": self.elapsed_ms,
                "cost_usd": self.cost_usd,
            }
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "CanonicalResponse":
        if not isinstance(data, Mapping):
            raise TypeError("CanonicalResponse.from_dict requires a mapping")
        unknown = set(data) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(
                f"Unknown CanonicalResponse fields: {', '.join(sorted(unknown))}"
            )
        return cls(**dict(data))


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

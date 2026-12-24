"""Deterministic offline scenarios for the Streamlit provider laboratory."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from llm_resilience.circuit_breaker import (
    CircuitBreakerLLMClient,
    CircuitBreakerOpenError,
)
from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import (
    HttpStatusError,
    Transport,
    TransportError,
    TransportTimeoutError,
)
from llm_resilience.types import CanonicalRequest

ROOT = Path(__file__).resolve().parents[1]


class ScenarioTransport(Transport):
    """Deterministic transport fixture. It never makes a network request."""

    def __init__(self, mode: str) -> None:
        if mode not in {"healthy", "timeout", "http_503", "recover_after_one_failure"}:
            raise ValueError("unknown provider simulation mode")
        self.mode = mode
        self.calls = 0

    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        should_fail = (
            self.mode in {"timeout", "http_503"}
            or (self.mode == "recover_after_one_failure" and self.calls == 1)
        )
        if should_fail:
            if self.mode == "http_503":
                raise HttpStatusError(503)
            raise TransportTimeoutError("Synthetic provider timeout")
        return {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": "Synthetic provider response: request completed.",
                },
                "finish_reason": "stop",
            }],
            "usage": {
                "prompt_tokens": 12,
                "completion_tokens": 9,
                "total_tokens": 21,
            },
        }


def run_simulation(mode: str, attempts: int, threshold: int) -> dict[str, Any]:
    """Run caller-initiated requests and return a JSON-friendly result."""
    if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 1:
        raise ValueError("attempts must be a positive integer")
    if isinstance(threshold, bool) or not isinstance(threshold, int) or threshold < 1:
        raise ValueError("threshold must be a positive integer")

    transport = ScenarioTransport(mode)
    registry = CapabilityRegistry(ROOT / "config" / "capabilities.json")
    adapter = InHouseChatAdapter(transport, registry, "standard")
    client = CircuitBreakerLLMClient(
        adapter, failure_threshold=threshold, recovery_timeout=30.0
    )
    rows: list[dict[str, Any]] = []
    successes = failures = blocked = 0

    for index in range(1, attempts + 1):
        request = CanonicalRequest(
            messages=[{
                "role": "user",
                "content": "Summarise the synthetic incident.",
            }],
            max_output_tokens=80,
            creativity=0.2,
            trace_id=f"demo-trace-{index}",
        )
        try:
            response = client.generate(request)
            successes += 1
            rows.append({
                "request": index,
                "result": "success",
                "detail": response.finish_reason or "completed",
                "elapsed_ms": response.elapsed_ms,
                "breaker": client.state.value,
            })
        except CircuitBreakerOpenError as exc:
            blocked += 1
            rows.append({
                "request": index,
                "result": "blocked",
                "detail": str(exc),
                "elapsed_ms": None,
                "breaker": client.state.value,
            })
        except TransportError as exc:
            failures += 1
            rows.append({
                "request": index,
                "result": "provider failure",
                "detail": type(exc).__name__,
                "elapsed_ms": None,
                "breaker": client.state.value,
            })

    return {
        "rows": rows,
        "successes": successes,
        "failures": failures,
        "blocked": blocked,
        "transport_calls": transport.calls,
        "breaker_state": client.state.value,
    }

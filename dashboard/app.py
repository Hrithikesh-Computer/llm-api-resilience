"""Interactive, offline LLM provider resilience laboratory."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from llm_resilience.circuit_breaker import (
    CircuitBreakerLLMClient,
    CircuitBreakerOpenError,
)
from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import HttpStatusError, Transport, TransportError, TransportTimeoutError
from llm_resilience.types import CanonicalRequest

ROOT = Path(__file__).resolve().parents[1]


class ScenarioTransport(Transport):
    """Deterministic transport fixture. It never makes a network request."""

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.calls = 0

    def post(self, url: str, payload: dict) -> dict:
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
                "message": {"role": "assistant", "content": "Synthetic provider response: request completed."},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 12, "completion_tokens": 9, "total_tokens": 21},
        }


st.set_page_config(page_title="LLM Provider Laboratory", page_icon="🧪", layout="wide")
st.title("LLM Provider Laboratory")
st.caption(
    "Offline simulation of provider outcomes using the repository's real adapter, "
    "canonical request and circuit-breaker interfaces. No API key or network access is used."
)

mode_label = st.selectbox(
    "Provider scenario",
    [
        "Healthy provider",
        "Timeout on every request",
        "HTTP 503 on every request",
        "One failure, then recovery",
    ],
)
mode = {
    "Healthy provider": "healthy",
    "Timeout on every request": "timeout",
    "HTTP 503 on every request": "http_503",
    "One failure, then recovery": "recover_after_one_failure",
}[mode_label]
attempts = st.slider("Independent requests to simulate", 1, 8, 5)
threshold = st.slider("Circuit-breaker failure threshold", 1, 5, 3)

if st.button("Run simulation", type="primary"):
    transport = ScenarioTransport(mode)
    registry = CapabilityRegistry(ROOT / "config" / "capabilities.json")
    adapter = InHouseChatAdapter(transport, registry, "standard")
    client = CircuitBreakerLLMClient(
        adapter, failure_threshold=threshold, recovery_timeout=30.0
    )
    request = CanonicalRequest(
        messages=[{"role": "user", "content": "Summarise the synthetic incident."}],
        max_output_tokens=80,
        creativity=0.2,
        trace_id="demo-trace",
    )
    rows = []
    successes = 0
    failures = 0
    blocked = 0
    for index in range(1, attempts + 1):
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

    a, b, c, d = st.columns(4)
    a.metric("Successful", successes)
    b.metric("Provider failures", failures)
    c.metric("Blocked by breaker", blocked)
    d.metric("Final breaker state", client.state.value.upper())
    st.dataframe(rows, use_container_width=True, hide_index=True)
    if successes:
        st.success("At least one simulated request completed.")
    if client.state.value == "open":
        st.warning("The circuit is open. Further calls are blocked until the recovery window permits a probe.")
    st.caption(
        f"Transport calls made: {transport.calls}. The library does not automatically retry or "
        "replay requests. Each row represents a separate caller-initiated request."
    )

with st.expander("What this simulation does and does not prove"):
    st.markdown(
        "- Uses the actual capability registry, request validation, adapter translation and circuit-breaker implementation.\n"
        "- Uses a deterministic in-memory transport fixture. It does not contact a provider.\n"
        "- The circuit breaker is fail-fast; it is not a retry or fallback engine.\n"
        "- Results validate only this local scenario. They do not establish live provider availability, "
        "production latency, cost, throughput or general reliability."
    )

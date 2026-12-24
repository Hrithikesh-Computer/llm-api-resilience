"""Interactive, offline LLM provider resilience laboratory."""
from __future__ import annotations

import streamlit as st

from simulation import run_simulation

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
    result = run_simulation(mode, attempts, threshold)
    a, b, c, d = st.columns(4)
    a.metric("Successful", result["successes"])
    b.metric("Provider failures", result["failures"])
    c.metric("Blocked by breaker", result["blocked"])
    d.metric("Final breaker state", result["breaker_state"].upper())
    st.dataframe(result["rows"], use_container_width=True, hide_index=True)
    if result["successes"]:
        st.success("At least one simulated request completed.")
    if result["breaker_state"] == "open":
        st.warning(
            "The circuit is open. Further calls are blocked until the recovery "
            "window permits a probe."
        )
    st.caption(
        f"Transport calls made: {result['transport_calls']}. The library does not "
        "automatically retry or replay requests. Each row represents a separate "
        "caller-initiated request."
    )

with st.expander("What this simulation does and does not prove"):
    st.markdown(
        "- Uses the actual capability registry, request validation, adapter translation and circuit-breaker implementation.\n"
        "- Uses a deterministic in-memory transport fixture. It does not contact a provider.\n"
        "- The circuit breaker is fail-fast; it is not a retry or fallback engine.\n"
        "- Results validate only this local scenario. They do not establish live-provider availability, "
        "production latency, cost, throughput or general reliability."
    )

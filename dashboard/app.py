"""Groq-backed LLM provider lab with an offline resilience simulator."""
from __future__ import annotations

import hmac
import os
import uuid
from pathlib import Path

import streamlit as st

from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import HttpStatusError, HttpTransport, TransportError
from llm_resilience.types import CanonicalRequest
from simulation import run_simulation

ROOT = Path(__file__).resolve().parents[1]
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


def get_groq_api_key() -> str:
    """Read the key from Streamlit Secrets first, then the server environment."""
    try:
        secret_value = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        secret_value = ""
    return str(secret_value or os.environ.get("GROQ_API_KEY", "")).strip()


def require_live_access() -> bool:
    """Require a shared server-side password before spending the Groq API key."""
    try:
        configured = st.secrets.get("APP_ACCESS_PASSWORD", "")
    except Exception:
        configured = ""
    expected = str(configured or os.environ.get("APP_ACCESS_PASSWORD", ""))
    if not expected:
        st.error(
            "Groq live mode is locked. Configure APP_ACCESS_PASSWORD in "
            "Streamlit Secrets or the server environment."
        )
        return False
    if st.session_state.get("live_mode_authenticated") is True:
        return True
    with st.form("groq-live-access"):
        entered = st.text_input("Live mode access password", type="password")
        submitted = st.form_submit_button("Unlock live mode")
    if submitted:
        if hmac.compare_digest(entered, expected):
            st.session_state["live_mode_authenticated"] = True
            st.rerun()
        st.error("Incorrect access password.")
    return st.session_state.get("live_mode_authenticated") is True


def run_groq_request(prompt: str, max_output_tokens: int):
    api_key = get_groq_api_key()
    if not api_key:
        raise RuntimeError("missing_groq_api_key")

    try:
        secret_model = st.secrets.get("GROQ_MODEL", "")
    except Exception:
        secret_model = ""
    model = str(
        secret_model or os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL)
    ).strip()
    registry = CapabilityRegistry(ROOT / "config" / "capabilities.json")
    transport = HttpTransport(GROQ_BASE_URL, api_key, timeout=45.0)
    client = InHouseChatAdapter(transport, registry, "groq")
    request = CanonicalRequest(
        messages=[{"role": "user", "content": prompt}],
        max_output_tokens=max_output_tokens,
        trace_id=f"groq-{uuid.uuid4().hex}",
    )
    # The default model is configured in the checked-in capability registry.
    # An override is accepted only when it matches that registered model.
    if registry.resolve_model("groq") != model:
        raise ValueError("GROQ_MODEL must match the registered Groq model profile.")
    return client.generate(request)


st.set_page_config(page_title="LLM Provider Resilience Lab", page_icon="🧪", layout="wide")
st.title("LLM Provider Resilience Lab")
st.caption(
    "Groq is the default live provider. Offline failure simulations remain available "
    "for deterministic resilience testing."
)

mode = st.radio(
    "Laboratory mode",
    ["Groq (live)", "Offline simulation"],
    horizontal=True,
)

if mode == "Groq (live)":
    if not require_live_access():
        st.stop()
    st.info(
        "Live mode sends your prompt to Groq. Provider usage may incur charges, "
        "and prompts are subject to Groq's data-handling terms."
    )
    st.caption(f"Default model: {DEFAULT_GROQ_MODEL}")
    prompt = st.text_area(
        "Prompt",
        placeholder="Ask Groq a question...",
        height=130,
        max_chars=4000,
    )
    max_tokens = st.slider("Maximum output tokens", 32, 2048, 512, step=32)
    if st.button("Send to Groq", type="primary", disabled=not prompt.strip()):
        if not get_groq_api_key():
            st.error(
                "Groq API key is not configured. Add GROQ_API_KEY in "
                "Streamlit Cloud → App settings → Secrets."
            )
        else:
            with st.spinner("Waiting for Groq..."):
                try:
                    response = run_groq_request(prompt.strip(), max_tokens)
                    st.subheader("Groq response")
                    st.write(response.text)
                    left, middle, right = st.columns(3)
                    left.metric("Latency", f"{response.elapsed_ms} ms")
                    middle.metric(
                        "Input tokens",
                        response.usage.get("prompt_tokens", "—"),
                    )
                    right.metric(
                        "Output tokens",
                        response.usage.get("completion_tokens", "—"),
                    )
                    st.caption(
                        "Live request completed. Latency and usage are from this "
                        "single response; they are not a reliability benchmark."
                    )
                except HttpStatusError as exc:
                    st.error(f"Groq returned HTTP {exc.status_code}. Check model access and rate limits.")
                except TransportError as exc:
                    st.error(
                        f"Groq request failed ({type(exc).__name__}). "
                        "Check connectivity and try again."
                    )
                except RuntimeError as exc:
                    if str(exc) == "missing_groq_api_key":
                        st.error("GROQ_API_KEY is not configured in the server secrets.")
                    else:
                        st.error("The live request could not be configured.")
                except Exception:
                    st.error(
                        "The live request could not be completed. Check the app "
                        "configuration and server logs; credentials are not shown."
                    )
else:
    st.subheader("Offline resilience simulation")
    st.caption("Uses a deterministic in-memory transport. No provider call or API key is used.")
    mode_label = st.selectbox(
        "Provider scenario",
        [
            "Healthy provider",
            "Timeout on every request",
            "HTTP 503 on every request",
            "One failure, then recovery",
        ],
    )
    scenario = {
        "Healthy provider": "healthy",
        "Timeout on every request": "timeout",
        "HTTP 503 on every request": "http_503",
        "One failure, then recovery": "recover_after_one_failure",
    }[mode_label]
    attempts = st.slider("Independent requests to simulate", 1, 8, 5)
    threshold = st.slider("Circuit-breaker failure threshold", 1, 5, 3)

    if st.button("Run simulation", type="primary"):
        result = run_simulation(scenario, attempts, threshold)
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

with st.expander("What this lab does and does not prove"):
    st.markdown(
        "- Groq live mode sends one real request through the repository's OpenAI-compatible adapter and bounded HTTPS transport.\n"
        "- Offline mode uses a deterministic in-memory transport and exercises the local adapter and circuit breaker.\n"
        "- The circuit breaker is fail-fast; it is not a retry or fallback engine.\n"
        "- A single live response does not establish provider availability, production latency, cost, throughput or general reliability."
    )

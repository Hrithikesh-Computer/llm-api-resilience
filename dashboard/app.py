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


def get_live_access_password() -> str:
    """Read the shared live-mode access gate from server-side configuration."""
    try:
        configured = st.secrets.get("APP_ACCESS_PASSWORD", "")
    except Exception:
        configured = ""
    return str(configured or os.environ.get("APP_ACCESS_PASSWORD", ""))


def require_live_access() -> bool:
    """Require a shared server-side password before spending the Groq API key."""
    expected = get_live_access_password()
    if not expected:
        st.warning(
            "Groq live mode is locked because APP_ACCESS_PASSWORD is not "
            "configured. Offline simulation is available without a provider "
            "credential or network call. To enable live Groq requests, configure "
            "APP_ACCESS_PASSWORD in Streamlit Secrets or the server environment."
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

st.markdown(
    """<style>
:root {
  color-scheme: light;
  --brand-canvas: #F7F8FA; --brand-surface: #FFFFFF;
  --brand-subtle: #EEF1F6; --brand-ink: #172033;
  --brand-muted: #5F6B7A; --brand-border: #DDE3EC;
  --brand-accent: #3157D5; --brand-accent-soft: #E9EEFF;
  --brand-deep: #111A2E; --brand-focus: #B9F3DD;
}
[data-testid="stAppViewContainer"] { background: var(--brand-canvas); color: var(--brand-ink); }
[data-testid="stHeader"] { background: rgba(255,255,255,.94); }
.block-container { max-width: 1280px; padding: 2rem 1.5rem 4rem; }
h1, h2, h3 { color: var(--brand-ink); letter-spacing: -.025em; }
h1 { font-weight: 750; } h2, h3 { font-weight: 700; }
p, li { line-height: 1.65; }
[data-testid="stSidebar"] { background: var(--brand-deep); border-right: 1px solid #26344D; }
[data-testid="stSidebar"] * { color: #F7F8FA; }
[data-testid="stSidebar"] input, [data-testid="stSidebar"] textarea,
[data-testid="stSidebar"] [data-baseweb="select"] * { color: var(--brand-ink); }
[data-testid="stMetric"] { padding: 1rem; background: var(--brand-surface); border: 1px solid var(--brand-border); border-radius: 1rem; box-shadow: none; }
[data-testid="stMetricLabel"] { color: var(--brand-muted); font-weight: 600; }
[data-testid="stMetricValue"] { color: var(--brand-ink); font-weight: 750; }
[data-testid="stTabs"] [role="tablist"] { gap: .5rem; border-bottom: 1px solid var(--brand-border); }
[data-testid="stTabs"] [role="tab"] { border-radius: .625rem .625rem 0 0; font-weight: 650; }
[data-testid="stTabs"] [aria-selected="true"] { color: var(--brand-accent); border-bottom-color: var(--brand-accent); }
[data-testid="stExpander"] { border: 1px solid var(--brand-border); border-radius: 1rem; background: var(--brand-surface); overflow: hidden; }
[data-testid="stDataFrame"], [data-testid="stTable"] { border: 1px solid var(--brand-border); border-radius: .75rem; overflow: hidden; }
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input, [data-testid="stSelectbox"] [data-baseweb="select"],
[data-testid="stMultiSelect"] [data-baseweb="select"] { border-radius: .625rem; }
.stButton button, [data-testid="stFormSubmitButton"] button { min-height: 2.65rem; border-radius: .625rem; font-weight: 650; padding-inline: 1.1rem; }
.stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] { background: var(--brand-accent); border-color: var(--brand-accent); }
:focus-visible { outline: 3px solid var(--brand-focus) !important; outline-offset: 2px !important; }
[data-testid="stAlert"] { border-radius: .75rem; }
@media (max-width: 700px) { .block-container { padding: 1.25rem 1rem 3rem; } h1 { font-size: 1.9rem; } [data-testid="stMetric"] { padding: .8rem; } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { scroll-behavior: auto !important; animation-duration: .01ms !important; transition-duration: .01ms !important; } }
</style>""",
    unsafe_allow_html=True,
)

st.title("LLM Provider Resilience Lab")
st.caption("Inspect one real provider request, then test failure handling in a controlled offline environment.")

guide = st.columns(3)
guide[0].markdown("**Live request** — Send one prompt through the Groq adapter and bounded HTTPS transport.")
guide[1].markdown("**Offline scenarios** — Reproduce healthy, timeout, HTTP 503, and recovery sequences without network calls.")
guide[2].markdown("**Inspect the boundary** — Review latency, token usage, circuit-breaker decisions, and limitations.")
st.info("A live response is a single observation—not a reliability benchmark. Offline scenarios are deterministic simulations, not measurements of Groq or another provider.")

live_mode_ready = bool(get_live_access_password() and get_groq_api_key())
mode = st.radio(
    "Choose a test path",
    ["Groq (live)", "Offline simulation"],
    index=1,  # Public visitors start with the zero-cost offline simulator.
    horizontal=True,
)

if mode == "Groq (live)":
    if not require_live_access():
        st.stop()
    st.info(
        "Live mode sends your prompt to Groq. Provider usage may incur charges, "
        "and prompts are subject to Groq's data-handling terms. Only run content "
        "you are comfortable sending to the configured provider."
    )
    st.caption(f"Configured model: {DEFAULT_GROQ_MODEL} · One request per run · No automatic retry or fallback")
    prompt = st.text_area(
        "Prompt to send",
        placeholder="Example: Explain why an API client should use bounded timeouts and typed errors.",
        height=130,
        max_chars=4000,
        help="Maximum 4,000 characters. Do not include credentials, confidential data, or personal information.",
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
                    st.subheader("Provider response")
                    st.write(response.text)
                    st.caption("This output is returned by the configured live model. Validate important technical or factual claims independently.")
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
    st.subheader("Offline failure simulation")
    st.caption("Uses a deterministic in-memory transport. No network request, provider credential, or paid model call is made.")
    if not live_mode_ready:
        if not get_live_access_password():
            st.info(
                "Live Groq mode is not enabled on this deployment. You can use "
                "all offline scenarios now; a server-side APP_ACCESS_PASSWORD "
                "and GROQ_API_KEY are required to unlock paid requests."
            )
        else:
            st.info(
                "GROQ_API_KEY is not configured. Offline scenarios remain fully "
                "available without external provider calls."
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
    scenario = {
        "Healthy provider": "healthy",
        "Timeout on every request": "timeout",
        "HTTP 503 on every request": "http_503",
        "One failure, then recovery": "recover_after_one_failure",
    }[mode_label]
    attempts = st.slider("Independent requests to simulate", 1, 8, 5)
    threshold = st.slider("Circuit-breaker failure threshold", 1, 5, 3)

    st.caption("Each row is a caller-initiated request. The circuit breaker blocks calls after the configured failure threshold; it does not replay failed requests.")
    if st.button("Run offline simulation", type="primary"):
        result = run_simulation(scenario, attempts, threshold)
        st.markdown("#### Simulation outcome")
        a, b, c, d = st.columns(4)
        a.metric("Successful", result["successes"])
        b.metric("Provider failures", result["failures"])
        c.metric("Blocked by breaker", result["blocked"])
        d.metric("Final breaker state", result["breaker_state"].upper())
        st.markdown("#### Outcome distribution")
        st.bar_chart(
            {
                "Requests": {
                    "Successful": result["successes"],
                    "Provider failure": result["failures"],
                    "Blocked by breaker": result["blocked"],
                }
            },
            horizontal=True,
            height=240,
        )
        st.markdown("#### Request-by-request trace")
        st.dataframe(result["rows"], use_container_width=True, hide_index=True)
        st.markdown("#### Resilience decision path")
        flow = """digraph resilience {
          graph [rankdir=LR, bgcolor="transparent", pad="0.25", nodesep="0.35", ranksep="0.55"];
          node [shape=box, style="rounded,filled", fillcolor="#eef4ff", color="#8aa7d6", fontname="Arial", fontsize=10, margin="0.14,0.09"];
          edge [color="#91a4bf", arrowsize=0.7];
          request [label="Caller request"];
          breaker [label="Circuit breaker"];
          transport [label="Provider transport"];
          success [label="Success"];
          failure [label="Failure counted"];
          blocked [label="Fail fast / blocked"];
          request -> breaker;
          breaker -> transport [label="closed"];
          transport -> success [label="response"];
          transport -> failure [label="error"];
          breaker -> blocked [label="open"];
        }"""
        st.graphviz_chart(flow, use_container_width=True)
        st.caption("Read the request sequence from top to bottom. A blocked request did not reach the synthetic transport.")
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

with st.expander("Interpretation, safety, and evidence limits"):
    st.markdown(
        "- Groq live mode sends one real request through the repository's OpenAI-compatible adapter and bounded HTTPS transport.\n"
        "- Offline mode uses a deterministic in-memory transport and exercises the local adapter and circuit breaker.\n"
        "- The circuit breaker is fail-fast; it is not a retry or fallback engine.\n"
        "- A single live response does not establish provider availability, production latency, cost, throughput or general reliability."
    )

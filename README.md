# LLM API Resilience

> **Portfolio pillar 02 — LLM infrastructure and provider abstraction.** A proof-of-concept that isolates business code from LLM vendor wire formats and model capability changes.
>
> **Also contributes to pillar 03 — Reliability, observability and evaluation:** bounded transport, normalized failures, adversarial contract tests, and documented observability limits.

## At a glance

A small proof-of-concept that isolates business code from LLM vendor wire formats and model capability changes.

```sh
make setup
make test
make eval
```

Requires GNU Make and `uv`. The evaluation checks adapter contracts offline with a fake transport.

**Deliberately not:** a production-ready client or reliability layer, live provider/model verification, or an automatic retry/fallback system.

### Provider support at a glance

| Capability | In-house / OpenAI-shaped | Anthropic Messages | LiteLLM and GoModel-shaped |
|---|---|---|---|
| Canonical messages and text | Supported | Supported | Compatibility payload only |
| Output token limit | Profile-gated | Profile-gated `max_tokens` | Profile-gated where defined |
| Temperature / sampling | Profile-gated | Profile-gated, 0–1 | Profile-gated |
| Tool use and structured output | Unsupported | Unsupported | Unsupported |
| Live provider validation | Not performed | Not performed | Not performed |

## Installation

After its first successful PyPI release, install the distribution:

```sh
python -m pip install hrithikesh-llm-api-resilience
```

The distribution name is `hrithikesh-llm-api-resilience`; the import package remains
`llm_resilience`. It has not been published yet.

## Publishing

The `publish-pypi.yml` workflow builds distributions and publishes only when a
GitHub Release is published, using PyPI Trusted Publishing (OIDC). Before the
first release, configure a PyPI pending publisher with owner
`Hrithikesh-Computer`, repository `llm-api-resilience`, workflow
`publish-pypi.yml`, and GitHub environment `pypi`. Recheck that the project
name is still available when configuring the publisher. No upload has been
made.

## Architecture

Business code depends on `LLMClient.generate(CanonicalRequest)`. The in-house adapter maps canonical fields using the capability registry, then calls the transport port. HTTP transports require HTTPS, allow only same-origin HTTPS redirects, bound request and response bodies to 1 MiB, apply a configurable per-operation timeout (30 seconds by default), and normalize transport failures; offline tests use fake transports. LiteLLM- and GoModel-shaped adapters are compatibility exercises, not configured product integrations.

Source: [`docs/architecture.mmd`](docs/architecture.mmd).

```mermaid
flowchart LR
    subgraph untrusted["UNTRUSTED DATA"]
        caller_input["Caller messages and options"]
        provider_output["Provider response and error payload"]
        capability_data["Illustrative capability profiles"]
    end
    subgraph app["Business application boundary"]
        business["Business code"]
        request["CanonicalRequest"]
        port["LLMClient port"]
        business --> caller_input
        caller_input --> request
        request --> port
    end
    subgraph local["Repository boundary"]
        adapter["InHouseChatAdapter"]
        registry["CapabilityRegistry"]
        config["config/capabilities.json"]
        transport["Transport port"]
        http["HttpTransport"]
        fake["FakeTransport"]
        tests["Translator and transport tests"]
        response["CanonicalResponse<br/>(text remains untrusted)"]
        port --> adapter
        config --> registry
        capability_data --> config
        registry --> adapter
        adapter --> transport
        adapter --> response
        transport --> http
        transport --> fake
        tests --> fake
        tests --> adapter
    end
    subgraph provider["External provider trust boundary"]
        endpoint["OpenAI-compatible API endpoint"]
    end
    http --> endpoint
    endpoint --> provider_output
    provider_output --> http
    http -->|"untrusted response"| transport
    transport --> adapter
    note["No tools or tool execution are included in this package"]
    local -.-> note
```

### Optional live provider smoke test

A manual GitHub Actions workflow can validate one real OpenAI-compatible provider
request without exposing prompt or response content in the workflow log.

1. In repository Settings → Environments, create `live-provider-smoke`.
2. Add environment secrets `LLM_PROVIDER_URL` (the provider's HTTPS API base URL)
   and `LLM_API_KEY`. Never commit these values.
3. Optionally add environment variable `LLM_MODEL_ALIAS`; it defaults to
   `standard` and must exist in `config/capabilities.json`.
4. Run **Manual live provider smoke test** from Actions.

The workflow is manual-only, uses the locked dependency set, and sends one
short request with an eight-token output limit. It reports the model alias,
elapsed time, and token usage, but never prints prompt or response content.
The call may incur provider charges. Do not use a production account unless
the cost and data-handling implications are understood. A successful smoke
test validates one request path only; it does not establish general provider
compatibility, reliability, or production readiness.

### Hosted dashboard access control

**Hosted app:** [LLM Provider Resilience Lab](https://llm-provider-resilience-lab.streamlit.app/).

The hosted dashboard keeps offline simulations available without a provider key.
Groq live requests require the server-side `APP_ACCESS_PASSWORD` Streamlit
Secret or environment variable. Configure a strong shared password before
enabling live mode; without it, live requests fail closed. The dashboard also
limits each prompt to 4,000 characters.

This is a shared-password gate, not per-user identity or a production
multi-tenant authentication system. Use an authenticated gateway or OIDC
provider for broader access.

### Optional observability instrumentation

The [`InstrumentedTransport`](docs/observability.md) accepts an OpenTelemetry tracer from the host application and emits low-cardinality request spans without prompt, completion, header, or credential attributes. Its fake-tracer tests establish local instrumentation behavior only; OTLP collector and non-production validation remain external.

### Deliberately Not Built

- **Transparent provider interchangeability:** canonical types reduce coupling,
  but capability profiles and payload behavior still require provider-specific
  verification.
- **Automatic retries or provider fallback:** the transport makes one request so a timeout cannot silently duplicate generation work. An optional in-process circuit breaker can fail fast after repeated transport failures; it does not replay requests.
- **Prompt-injection defenses, output schemas, or tool execution:** this package
  is an API boundary, not an agent runtime; model text is not authorization.

### How This Fails

| Failure mode | Detection | What happens next |
|---|---|---|
| An alias or capability configuration is missing, malformed, or refers to an unknown model. | Registry validation raises an explicit configuration error; registry tests cover malformed profiles and aliases. | Correct the profile/alias and rerun offline tests. Do not fall back to a guessed provider model. |
| An unsupported vendor option is supplied or a reserved field is tampered with. | The adapter gates supported fields and tests cover reserved-field protection and dropped options. | Inspect the selected capability profile and caller request; unsupported fields are dropped/logged rather than silently promoted. |
| The provider times out or returns an HTTP failure. | The transport normalizes timeout/network/status failures; status errors omit the response body. | Propagate the typed failure. The library does not retry or fall back; the caller must apply its own deadline-aware policy or escalate. |
| The provider sends an oversized response, the configured endpoint is not HTTPS, or a redirect changes origin or downgrades to HTTP. | The HTTP transport reads at most 1 MiB plus one byte, rejects non-HTTPS base URLs before network I/O, and permits only same-origin HTTPS redirects. | Handle `ResponseTooLargeError` or correct the endpoint configuration; no response body is logged or credentials forwarded to another origin. |
| A canonical request contains invalid output limits or sampling options. | Runtime validation rejects invalid token counts, creativity outside 0–2, unsupported reasoning levels, and malformed optional field types before transport. | Correct the request rather than relying on type hints or provider-side rejection. |
| The provider response is malformed or lacks the expected shape. | Transport response validation raises `InvalidResponseError`; fake-transport tests exercise invalid responses. | Reject the response and let the caller decide whether to stop or request a new generation; do not parse it as a success-shaped fallback. |
| Prompt injection or unsafe/malformed model text is treated as trusted instructions. | This package has no prompt-injection defense or output-schema enforcement, so detection must occur in the integrating application. | Treat prompt and response content as untrusted, validate before use, and require independent authorization or human review for high-risk actions. Tool execution is outside this library's scope. |

### Decision Records

- [ADR-001: Keep business code on a canonical client port](docs/adr/ADR-001-canonical-client-port.md)
- [ADR-002: Gate translated parameters on explicit capabilities](docs/adr/ADR-002-explicit-capability-policy.md)
- [ADR-003: Do not retry provider calls implicitly](docs/adr/ADR-003-no-implicit-retries.md)

## Limitations and Non-Goals

- This is a proof-of-concept, not a production-ready client or reliability layer.
- Requests are not retried. An optional in-process circuit breaker is available, but there is no distributed breaker, rate limiter, connection pool, or fallback provider. `is_retryable_error()` is only a transient-failure classification; it does not mean replay is safe.
- HTTP transport timeout defaults to 30 seconds and may be configured per transport. It is the underlying blocking operation timeout, not a total request deadline; synchronous requests have no cancellation API.
- The adapter rejects serialized JSON requests larger than 1 MiB before invoking a transport, and the HTTP transport independently enforces the same request cap before network I/O. It requires an absolute HTTPS base URL, permits only same-origin HTTPS redirects, and reads at most 1 MiB plus one response byte before rejecting an oversized response. It targets an OpenAI-compatible chat-completions path; provider-specific behavior is not verified by live tests.
- Capability profiles are illustrative configuration, not verified provider contracts. The LiteLLM- and GoModel-shaped adapters do not call or configure those products.
- The package does not provide secret management, key rotation, distributed tracing, or guarantees about provider data retention.


## Relationship to the wider research portfolio

This repository isolates the provider-facing API boundary. It complements
[production-agentic-ai](https://github.com/Hrithikesh-Computer/production-agentic-ai),
which studies agent orchestration, authority, approval, and recovery boundaries:
the two repositories address adjacent system layers, but neither is a deployed
integration of the other.

The broader
[research-prerequisites](https://github.com/Hrithikesh-Computer/research-prerequisites)
guide provides methodology for experimental design, evidence appraisal, and
reproducibility. The
[hard-problems-polya](https://github.com/Hrithikesh-Computer/hard-problems-polya)
repository explores a separate correctness-oriented problem-solving workflow.

For the canonical public project catalog, typed relationship graph, and
portfolio synchronization boundaries, see the
[ecosystem integration guide](https://github.com/Hrithikesh-Computer/github-research-visibility/blob/main/docs/ECOSYSTEM_INTEGRATION.md).
These links describe research relationships only; they do not imply shared
runtime dependencies or live provider integration.

## Security

See [SECURITY.md](SECURITY.md) for private vulnerability reporting and [the threat model](docs/threat-model.md) for the controls evidenced by tests and the gaps that remain.
See the [evidence ledger](docs/EVIDENCE.md) for claim-to-evidence links and the latest local verification status.

### Adversarial Boundary Checks

These are deterministic local tests of this API boundary, not tests of a live provider or model safety. Check the [public Security workflow history](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/workflows/security.yml) for remote status; a passing public-branch run does not verify unmerged local changes.

| Attack or probe | Expected defense | Result |
|---|---|---|
| Prompt-injection text in a user message | Keep it as untrusted text; do not grant it tool authority. This is not a prompt-injection mitigation. | Pass: unchanged text is sent; no tool fields are added (`test_prompt_injection_text_remains_untrusted_payload_not_tool_authority`). |
| Tool-argument or tool-field tampering through `vendor_options` | Never pass through tool-execution fields, even if a capability profile marks them supported. | Pass: all tested tool fields are omitted (`test_vendor_options_cannot_enable_tool_execution`). |
| Serialized request just over 1 MiB | Reject before invoking any transport; accept the exact 1 MiB boundary. | Pass: adapter rejection and exact-limit/network-boundary cases (`test_oversized_canonical_request_is_rejected_before_transport`, `test_request_at_one_mibibyte_is_accepted`, `test_request_over_one_mibibyte_is_rejected_before_network`). |
| Provider response exceeds 1 MiB or base URL uses HTTP | Reject the response and reject insecure or credential-bearing URL forms before network I/O. | Covered by `test_response_over_one_mibibyte_is_rejected` and `test_http_base_url_is_rejected_before_credentials_can_be_sent`. |
| Redirect targets HTTP, another HTTPS origin, or a URL containing userinfo | Reject the redirect rather than downgrade TLS or forward authorization credentials elsewhere. | Pass: all three redirect targets are rejected by `test_redirects_cannot_downgrade_or_forward_credentials_to_another_origin`. |
| Invalid optional canonical fields | Reject invalid values before transport rather than passing them to a provider. | Covered by `test_invalid_optional_canonical_fields_are_rejected_before_transport`. |
| Malformed provider choice/message/content | Raise `InvalidResponseError`; do not return a success-shaped empty response. | Pass: malformed-shape cases (`test_malformed_provider_choice_is_rejected`). |
| Prompt/response secret-leak probe | Do not write prompt or model response values to parameter logs. | Pass: sentinels absent from captured logs (`test_prompt_and_provider_response_are_not_written_to_logs`). |

## Engineering evidence

- [Offline adapter contract evaluation](docs/evaluations.md) measures request translation only; it is not an evaluation of model answer quality.
- [Observability](docs/observability.md) documents the failure classes and current logging boundary.
- [Reliability](docs/reliability.md) records implemented behavior and gaps.
- Install the locked test environment with `make setup`; run `make test`, `make lint`, `make eval`, or `make demo`. Requires GNU Make and uv.
- Read [CONTRIBUTING.md](CONTRIBUTING.md), [Engineering Principles](docs/engineering-principles.md), [Principles](docs/PRINCIPLES.md), [ROADMAP.md](ROADMAP.md), and [CHANGELOG.md](CHANGELOG.md) before proposing changes.

## Run tests

```powershell
make setup
make test
```

## Usage

Set `LLM_PROVIDER_URL` to an OpenAI-compatible API base URL and `LLM_API_KEY` to a provider key. `.env.example` documents the expected environment variables but is not loaded automatically. The request path below is assembled at the application boundary; business logic can depend on the `LLMClient` port and canonical request/response types.

```python
import os

from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import HttpTransport
from llm_resilience.types import CanonicalRequest

registry = CapabilityRegistry("config/capabilities.json")
transport = HttpTransport(
	os.environ["LLM_PROVIDER_URL"],
	os.environ["LLM_API_KEY"],
)
client = InHouseChatAdapter(
	transport,
	registry,
	os.environ.get("LLM_MODEL_ALIAS", "standard"),
)
response = client.generate(
	CanonicalRequest(messages=[{"role": "user", "content": "Hello"}])
)
print(response.text)
```

The transport appends `/chat/completions` to the base URL. Transport failures are reported as `HttpStatusError`, `TransportTimeoutError`, `TransportNetworkError`, `InvalidResponseError`, or `ResponseTooLargeError`. This POC does not retry requests.
Invalid canonical requests raise `RequestValidationError`; requests whose serialized body exceeds 1 MiB raise its `RequestTooLargeError` subtype before any transport is called. HTTP responses are capped at 1 MiB.

## Canonical value-object guarantees

`CanonicalRequest` and `CanonicalResponse` are frozen dataclasses. Their nested
dictionary and list values are copied at construction and then frozen recursively
using list-/dict-compatible wrappers:

- Mutating an original caller-owned list or dictionary after construction does
  not change the canonical value.
- Normal in-place operations on nested lists and dictionaries raise `TypeError`
  instead of changing the canonical value.
- The wrappers remain `list` and `dict` subclasses, so existing indexing,
  iteration, equality, adapter payload assembly, and JSON serialization patterns
  remain compatible.
- `to_dict()` returns plain detached dictionaries for JSON and persistence.
- `from_dict()` reconstructs canonical values after accepting plain mappings.
- Canonical dataclasses support equality and hashing for JSON-compatible nested
  data.

These guarantees are for normal Python mutation APIs. They are not a security
boundary against deliberate use of base-class bypass methods or arbitrary
callable objects stored outside JSON-compatible canonical fields. There is no
schema registry that validates every nested vendor or provider value; the
existing validation rules remain the contract for canonical fields.

The result is a standard-library-only snapshot: constructor inputs are copied,
the value object cannot be reassigned at the top level, nested containers cannot
be mutated through normal APIs, and JSON conversion can be explicit or delegated
to `json.dumps()` through the plain dictionaries returned by `to_dict()`.

## Second provider adapter: Anthropic Messages

The repository includes a deterministic Anthropic Messages compatibility
adapter. It demonstrates that one canonical request can reach a genuinely
different provider wire format without changing business-code call sites:

- [AnthropicMessagesAdapter](src/llm_resilience/anthropic_adapter.py) owns
  Anthropic request/response translation.
- [AnthropicMessagesTransport](src/llm_resilience/anthropic_transport.py)
  owns the `/v1/messages` endpoint, `x-api-key`, API version header, and
  existing HTTPS/body/error controls.
- [Shared provider contract tests](tests/test_shared_provider_contract.py)
  exercise both the OpenAI-compatible and Anthropic paths with fake transports.

### Supported canonical capabilities

| Canonical capability | OpenAI-shaped adapter | Anthropic Messages adapter |
|---|---|---|
| Messages and text | Supported | Supported; system/developer messages become the Anthropic `system` field |
| Maximum output tokens | Profile-gated `max_completion_tokens` | Profile-gated `max_tokens`; omission uses `default_max_tokens` |
| Creativity | Profile-gated `temperature` | Profile-gated `temperature`, only for values from 0 through 1 |
| Trace ID | Logged only | Logged only |
| Text response | Supported | Text blocks are concatenated |
| Finish reason | Provider value retained | Common stop reasons normalized |
| Token usage | OpenAI-style keys normalized | Anthropic input/output keys normalized to canonical usage |

### Unsupported or provider-specific capabilities

- Reasoning effort: provider-specific behavior is not normalized. It is dropped
  and logged unless a future profile and adapter contract explicitly defines it.
- JSON schema: provider structured-output formats are not normalized and are
  dropped.
- Tool calls and tool-choice fields: always unavailable in this package.
- Provider-specific vendor options: passed only when the selected profile lists
  the exact option as supported; reserved fields are always blocked.
- Anthropic-specific credentials, API version, endpoint path, stop reasons,
  content blocks, and system-message placement remain provider adapter concerns.

The Anthropic adapter is a mockable HTTP POC, not a claim of live provider
compatibility. Unit tests use deterministic fake transports. A live call would
require separate credentials and opt-in provider-contract verification.

## Provider-independent contract suite

The shared provider contract suite parametrizes:

- In-house OpenAI-compatible adapter
- LiteLLM compatibility adapter
- GoModel compatibility adapter
- Anthropic Messages adapter

It reuses the same cases for valid and invalid requests, missing fields,
unsupported/provider-specific parameters, usage, finish reasons, malformed
responses, normalized transport errors, timeouts, and retryability. Adapter-
specific response and request shapes remain in separate provider-specific tests
and fixtures rather than being hidden behind stronger abstraction.

The suite asserts only the canonical behavior shared by adapters. It does not
implement retries or claim live provider compatibility. `is_retryable_error`
classifies normalized failures for callers; the library still makes one request
per `generate` call. The optional circuit breaker wraps an `LLMClient` and can
reject calls while a provider is failing without replaying a generation.

## Resilience boundary

| Capability | Status | Behavior |
|---|---|---|
| Timeout | Implemented | Configurable positive finite per-operation timeout, 30 seconds by default; not a total deadline |
| Error normalization | Implemented | HTTP status, timeout, network, invalid JSON/shape, and oversized-response errors are typed |
| Retry classification | Implemented, advisory only | Timeout/network errors and HTTP 408, 429, and 5xx are transient; this says nothing about duplicate-generation safety |
| Automatic retry, backoff, jitter | Not implemented | One attempt per `generate`; no exponential backoff or jitter |
| Rate limiting | Not implemented | 429 is classified, but no local or distributed limiter/budget exists |
| Circuit breaker | Optional, in-process | `CircuitBreakerLLMClient` opens after a configurable number of normalized transport failures, then permits one half-open recovery probe. It does not retry or coordinate across processes. | See the [concurrent completion case study](docs/case-studies/circuit-breaker-concurrent-completions.md) for the stale-response regression scenario.
| Cancellation/deadline propagation | Not implemented | Synchronous HTTP call cannot be cancelled via the client API; timeout is per blocking operation |
| Duplicate-request protection | Not implemented | No idempotency key or provider-independent deduplication |
| Observability | Basic | Start, success, and normalized failure events include trace ID; failure logs contain error type and HTTP status only, not request/response data |
| Provider fallback | Not implemented | Failures propagate; no automatic provider selection or failover |

Generation is a POST and a timeout cannot reveal whether the provider already
completed or billed the request. The client therefore does not automatically
retry even when the error is classified transient. Any future retry feature
requires explicit provider-supported idempotency semantics, bounded deadline
and budget handling, and failure-injection tests before it can replay requests.

## Key files

- `src/llm_resilience/types.py`: canonical request and response types
- `src/llm_resilience/port.py`: business-facing LLM port
- `src/llm_resilience/policy.py`: capability registry
- `src/llm_resilience/circuit_breaker.py`: opt-in, single-process circuit breaker
- `config/capabilities.json`: owned capability override configuration
- `src/llm_resilience/inhouse_adapter.py`: thin vendor adapter
- `src/llm_resilience/litellm_adapter.py`: candidate adopted-tool shape
- `src/llm_resilience/gomodel_adapter.py`: candidate gateway shape

## POC and POT

See `docs/POC.md` and `docs/POT.md`. Live API testing is intentionally disabled by default.

The model names and capability records in `config/capabilities.json` are illustrative, not verified provider contracts. Verify each model and parameter against the provider before relying on the table. `LiteLLMCompatibilityAdapter` and `GoModelCompatibilityAdapter` currently exercise compatible payload shapes only; they do not call or configure those products directly.

`vendor_options` is an escape hatch for provider-specific fields. A field is passed only when the selected model profile explicitly lists it as supported, and reserved request fields cannot be overridden. Tool-execution fields are always dropped because this package has no tool runtime. Prefer canonical request fields where available.

## Rules

- No vendor fields in business code or prompt records.
- Repository-owned capability profiles are the current policy source; no third-party capability table or dynamic discovery is integrated.
- Every dropped or remapped parameter is logged with alias and concrete model.
- Model swaps require a configuration change, not a business-code deployment.

## Lessons Learned / Trade-offs

- I initially enforced the 1 MiB request cap only in `HttpTransport`, which
  could allow oversized payloads to reach another transport implementation.
  I moved equivalent serialized-size validation into the adapter translation
  path and retained a defense in depth check in HTTP transport.
- A canonical request boundary reduces vendor coupling, but it does not make
  provider behavior interchangeable or remove the need to verify capabilities.
- Explicit capability allowlists make unsupported parameters visible and
  prevent silent pass-through, at the cost of maintaining model-specific data.
- Fake-transport tests are deterministic and useful for adapter contracts;
  they do not establish live provider compatibility, model quality, latency, or
  cost. Those remain unmeasured here.
- Retries, circuit breaking, rate limiting, fallback, and redaction remain
  gaps; describing the gaps is not evidence that the controls exist.

## Related Projects

- [hard-problems-polya](https://github.com/Hrithikesh-Computer/hard-problems-polya) demonstrates a structured reasoning and verification practice that is independent of this API adapter.
- [median-two-sorted-arrays-polya](https://github.com/Hrithikesh-Computer/median-two-sorted-arrays-polya) explores how explicit input contracts shape algorithm selection and testing.
- [production-agentic-ai](https://github.com/Hrithikesh-Computer/production-agentic-ai) places the LLM boundary problem in a broader agent reliability context; this proof of concept is not integrated into that repository.

## How this repository connects to the wider research portfolio

This repository isolates application code from LLM provider wire formats and capability changes. It complements [Production Agentic AI](https://github.com/Hrithikesh-Computer/production-agentic-ai): the latter investigates agent authority, approval, and recovery boundaries; this repository investigates the provider/client and transport boundary. They remain independent projects and are not presented as a shared deployed stack.

Use [Research Prerequisites](https://github.com/Hrithikesh-Computer/research-prerequisites) for cross-cutting research design and evidence practices. Public project metadata and relationship mapping are maintained separately in [GitHub Research Visibility](https://github.com/Hrithikesh-Computer/github-research-visibility).

For the maintained cross-repository catalog and relationship contract, see the [ecosystem integration guide](https://github.com/Hrithikesh-Computer/github-research-visibility/blob/main/docs/ECOSYSTEM_INTEGRATION.md).

## Citing this work

If you use this proof of concept in research or engineering work, cite the software. GitHub can render the citation metadata from [CITATION.cff](CITATION.cff).

**BibTeX (repository version):**

```bibtex
@software{nimje_llm_api_resilience,
  author  = {Ritikesh Nimje},
  title   = {LLM API Resilience},
  url     = {https://github.com/Hrithikesh-Computer/llm-api-resilience},
  version = {0.1.0}
}
```

No DOI is claimed for the moving repository branch. Cite a DOI-bearing archived release when one is available. This is a proof of concept, not a claim of live-provider or production reliability validation.



## Interactive provider laboratory

The Streamlit lab at [`dashboard/app.py`](dashboard/app.py) defaults to **offline simulation unless both** server-side `APP_ACCESS_PASSWORD` and `GROQ_API_KEY` are configured. When both are present, Groq live mode is selected by default and still requires the user to unlock it with the access password. Offline simulation remains available either way.

```bash
python -m pip install -e .
python -m pip install -r requirements-dashboard.txt
streamlit run dashboard/app.py
```

To unlock live requests, configure both `APP_ACCESS_PASSWORD` and `GROQ_API_KEY` through Streamlit Cloud → App settings → Secrets (or the server environment for local hosting). Without either setting, the app opens directly in offline mode. The app never asks users to paste a key into the interface and never prints credentials. The default model is `openai/gpt-oss-120b`; `GROQ_MODEL` may be set only to the model registered in `config/capabilities.json`. The endpoint is `https://api.groq.com/openai/v1`. Live requests may incur charges and send the entered prompt to Groq.

Offline mode uses a deterministic in-memory transport for healthy, timeout, HTTP 503, and recovery scenarios. It does not contact a provider. Neither one live request nor the offline simulation establishes production reliability, latency, throughput, or model quality. The client does not automatically retry or replay requests.

## Deploy the provider laboratory

Streamlit Community Cloud configuration:

- Repository: `Hrithikesh-Computer/llm-api-resilience`
- Main file: `dashboard/app.py`
- Dependency file: root `requirements.txt`
- Required to enable live mode: `APP_ACCESS_PASSWORD` and `GROQ_API_KEY`
- Optional environment variable: `GROQ_MODEL` (defaults to `openai/gpt-oss-120b`)

With neither secret configured, the app remains usable in offline simulation mode. Configuring only one secret does not enable live mode.

Add the API key privately in Streamlit Cloud → App settings → Secrets. Do not put it in GitHub, README files, source code, or chat messages.

## Portfolio presentation

Public-facing portfolio copy follows the [canonical brand system](https://github.com/Hrithikesh-Computer/Hrithikesh-Computer/blob/main/docs/BRAND_SYSTEM.md). Repository-specific technical terminology, evidence boundaries, and operating instructions remain authoritative here.


## Verified technical note

See [provider-resilience-field-note.md](docs/engineering-notes/provider-resilience-field-note.md) for the inspected architecture, test evidence, failure modes, and measurement boundaries.
# LLM API Resilience

## At a glance

A small proof-of-concept that isolates business code from LLM vendor wire formats and model capability changes.

```sh
make setup
make test
make eval
```

Requires GNU Make and `uv`. The evaluation checks adapter contracts offline with a fake transport.

**Deliberately not:** a production-ready client or reliability layer, live provider/model verification, or an automatic retry/fallback system.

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

Business code depends on `LLMClient.generate(CanonicalRequest)`. The in-house adapter maps canonical fields using the capability registry, then calls the transport port. The HTTP transport requires HTTPS, allows only same-origin HTTPS redirects, bounds request and response bodies, applies a fixed timeout, and normalizes transport failures; offline tests use a fake transport. LiteLLM- and GoModel-shaped adapters are compatibility exercises, not configured product integrations.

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

### Deliberately Not Built

- **Transparent provider interchangeability:** canonical types reduce coupling,
  but capability profiles and payload behavior still require provider-specific
  verification.
- **Automatic retries, circuit breaking, or fallback:** the transport makes
  one request so a timeout cannot silently duplicate generation work.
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
| Prompt injection or unsafe/malformed model text is treated as trusted instructions. | This package has no prompt-injection defense or output-schema enforcement, so detection must occur in the integrating application. | Treat prompt and response content as untrusted, validate before use, and require independent authorization/human review for high-risk actions. No tool call is available here. |

### Decision Records

- [ADR-001: Keep business code on a canonical client port](docs/adr/ADR-001-canonical-client-port.md)
- [ADR-002: Gate translated parameters on explicit capabilities](docs/adr/ADR-002-explicit-capability-policy.md)
- [ADR-003: Do not retry provider calls implicitly](docs/adr/ADR-003-no-implicit-retries.md)

## Limitations and Non-Goals

- This is a proof-of-concept, not a production-ready client or reliability layer.
- Requests are not retried. There is no circuit breaker, rate limiter, connection pool, or fallback provider.
- The adapter rejects serialized JSON requests larger than 1 MiB before invoking a transport. The HTTP transport requires an absolute HTTPS base URL, permits only same-origin HTTPS redirects, and reads at most 1 MiB plus one response byte before rejecting an oversized response. It uses a fixed 30-second timeout and targets an OpenAI-compatible chat-completions path; provider-specific behavior is not verified by live tests.
- Capability profiles are illustrative configuration, not verified provider contracts. The LiteLLM- and GoModel-shaped adapters do not call or configure those products.
- The package does not provide secret management, key rotation, distributed tracing, or guarantees about provider data retention.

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

## Key files

- `src/llm_resilience/types.py`: canonical request and response types
- `src/llm_resilience/port.py`: business-facing LLM port
- `src/llm_resilience/policy.py`: capability registry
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
- Capability overrides take precedence over third-party tables.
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

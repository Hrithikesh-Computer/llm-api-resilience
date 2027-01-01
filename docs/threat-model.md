# Threat Model

**Scope:** the canonical LLM request types, capability registry, adapters, HTTP transport, and offline tests. This is a lightweight STRIDE review of a proof-of-concept, not a security certification or a provider integration assessment.

## Assets and boundaries

- Provider credentials, prompts, model output, and capability configuration.
- Trust boundaries: business application to this library; library to local configuration; HTTP transport to an external provider.
- The package exposes a generation port only; it does not implement application tools or an agent runtime.

## STRIDE and LLM-specific review

| Threat | Scenario | Existing controls and test evidence | Remaining gap |
|---|---|---|---|
| Spoofing | An application supplies an unexpected model alias or configuration entry. | Registry shape, alias, and referenced-model checks fail explicitly; see [`test_capability_registry.py`](../tests/test_capability_registry.py). | No authenticated model identity or provider contract verification is implemented. |
| Tampering | Vendor options overwrite reserved fields or unsupported parameters reach a provider. | The adapter blocks reserved keys and gates optional fields on the selected capability profile; see `test_vendor_options_cannot_override_reserved_or_unsupported_fields` in [`test_translators.py`](../tests/test_translators.py). | `CanonicalRequest` message contents and model outputs are not deeply validated or sanitized. |
| Repudiation | A translation decision cannot be diagnosed without logging prompt contents. | Parameter events record action, alias, model, and parameter name; they do not need prompt text for the current translation path. | There is no correlated request ID, audit store, or policy for arbitrary caller-supplied log details. |
| Information disclosure | Provider keys, sensitive prompts, or provider error bodies leak to logs or callers. | The key is sent in the HTTP authorization header; status errors omit the provider response body, covered by `test_http_status_error_exposes_status_without_body` in [`test_transport.py`](../tests/test_transport.py). | No prompt/response redaction, secret manager, key rotation, or data-minimization control exists. Callers must not submit data they are not authorized to send. |
| Denial of service | Slow responses, large input, or repeated calls consume resources or exhaust provider quotas. | HTTP calls use a 30-second timeout; serialized request/response bodies are capped at 1 MiB; an optional thread-safe circuit breaker can stop calls after repeated normalized transport failures. Focused offline tests cover timeout, size boundaries, and breaker state transitions. | No request-rate, token, cost, or concurrency budget; no retry/backoff or provider fallback. The circuit breaker is opt-in and does not bound in-flight requests already admitted while closed. |
| Elevation of privilege | A model response or vendor field is treated as authority to invoke an application action. | The package has no tool execution API; vendor-specific fields are capability-gated. | No least-privilege tool system exists here. Application integrations must authorize actions outside model output. |
| Prompt injection / insecure output handling | Untrusted prompt text manipulates model behavior, or malformed model output is trusted. | Canonical messages are shape-validated; provider choices and message content are structurally validated. Tool-execution fields are blocked. Focused offline tests cover these boundaries. | Prompt injection is not detected or neutralized; there is no semantic output-schema validator or safe rendering/execution layer. |
| Dependency and data exposure | Dependency drift introduces vulnerable code, or prompts leave the caller's approved data boundary. | `uv.lock` pins the environment; the security workflow runs `pip-audit` and generates an SBOM. Parameter logs omit prompt/response content. | The workflow has not run on a remote repository; the caller must still assess provider retention, data handling, and key management. |

## OWASP Top 10 for LLM Applications (2026)

The mapping follows the OWASP 2026 list. It records applicability and tested boundaries, not certification or complete mitigations.

| OWASP risk | Applicability and current evidence | Remaining gap |
|---|---|---|
| LLM01 Prompt Injection | Applicable to caller-supplied messages; tests confirm content remains data at this API boundary and does not create tool authority. | No prompt-injection detection or mitigation is implemented. |
| LLM02 Sensitive Information Disclosure | Applicable; parameter logs exclude prompt and response content, and provider error bodies are omitted from status exceptions. | No redaction service, secret manager, key rotation, or provider-retention control. |
| LLM03 Excessive Agency | The package has no tool runtime; `tools`, `tool_choice`, `functions`, `function_call`, and `parallel_tool_calls` cannot pass through `vendor_options`. | There is no application authorization layer because this package cannot execute actions. |
| LLM04 Supply Chain | Applicable; dependency versions are locked and CI is configured for dependency audit and SBOM generation. | Remote workflow execution and resulting audit findings are not yet verified. |
| LLM05 Data and Model Poisoning | Not applicable to this repository boundary; it contains no model training or data-ingestion pipeline. | No model or dataset provenance assessment is included. |
| LLM06 Unbounded Consumption | Applicable; serialized JSON requests are capped at 1 MiB and HTTP calls have a 30-second timeout. | No request-rate, token, cost, or concurrency budget. |
| LLM07 Misinformation | Applicable to model output, which is returned as untrusted text. | No factuality evaluation or grounding is implemented. |
| LLM08 Hidden Context Exposure | Applicable to provider/model behavior; the adapter cannot inspect hidden provider context. | No provider-side context controls or leakage evaluation. |
| LLM09 Vector and Embedding Weaknesses | Not applicable; there is no retrieval, vector store, or embedding path. | Reassess if retrieval is added. |
| LLM10 Improper Output Handling | Applicable; malformed response structure is rejected before a canonical response is returned. | No semantic schema validation, safe renderer, or downstream execution boundary. |

## Control inventory

| Control | Status |
|---|---|
| Capability configuration validation and explicit unsupported-field handling | Implemented and covered by registry/translator tests |
| Provider HTTP timeout and normalized transport failures | Implemented and covered by transport tests |
| Provider error-body omission from status exceptions | Implemented and covered by transport tests |
| Canonical message validation and response-shape validation | Implemented and covered by focused offline tests; this is not semantic prompt/output safety |
| Serialized request and response size limits | Implemented at 1 MiB; request limits are checked before transport, response limits before JSON decoding; exact-boundary and over-limit cases are tested |
| Prompt/response redaction | Not implemented; current parameter logs do not include prompt or response values |
| Retry with backoff; rate limiting; token/cost/concurrency budgets | Not implemented; each `generate` call makes one provider request and the optional circuit breaker does not retry |
| Least-privilege tool access and audit logging | Not applicable to this port-only proof-of-concept; no tools or audit service are included |

## Operating guidance

- Treat user messages, provider responses, and capability data as untrusted.
- Keep provider credentials outside source control and avoid logging request/response payloads.
- Use only data approved for the configured provider; this library does not redact or enforce data policy.
- Do not treat model output as authorization or executable instructions.
- The default test suite is offline; passing it does not verify a provider's live contract.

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
| Denial of service | Slow responses, large input, or repeated calls consume resources or exhaust provider quotas. | HTTP calls use a fixed 30-second timeout, asserted by `test_post_returns_json_object_and_sends_auth` in [`test_transport.py`](../tests/test_transport.py). | No request-size limit, rate limiter, retry/backoff, circuit breaker, or fallback exists. |
| Elevation of privilege | A model response or vendor field is treated as authority to invoke an application action. | The package has no tool execution API; vendor-specific fields are capability-gated. | No least-privilege tool system exists here. Application integrations must authorize actions outside model output. |
| Prompt injection / insecure output handling | Untrusted prompt text manipulates model behavior, or malformed model output is trusted. | The transport requires a JSON object; `generate` returns text and raw response data. | No prompt-injection defense, output schema enforcement, or safe rendering/execution layer is implemented. |
| Dependency and data exposure | Dependency drift introduces vulnerable code, or prompts leave the caller's approved data boundary. | Tests use fake transport by default; live calls require caller configuration. | Dependencies are version-ranged, no CI dependency audit is configured, and the caller must assess provider retention and data handling. |

## Control inventory

| Control | Status |
|---|---|
| Capability configuration validation and explicit unsupported-field handling | Implemented and covered by registry/translator tests |
| Provider HTTP timeout and normalized transport failures | Implemented and covered by transport tests |
| Provider error-body omission from status exceptions | Implemented and covered by transport tests |
| Input validation for prompts and outputs; redaction | Not implemented |
| Retry with backoff; circuit breaker; rate limiting | Not implemented; each `generate` call makes one provider request |
| Least-privilege tool access and audit logging | Not applicable to this port-only proof-of-concept; no tools or audit service are included |

## Operating guidance

- Treat user messages, provider responses, and capability data as untrusted.
- Keep provider credentials outside source control and avoid logging request/response payloads.
- Use only data approved for the configured provider; this library does not redact or enforce data policy.
- Do not treat model output as authorization or executable instructions.
- The default test suite is offline; passing it does not verify a provider's live contract.

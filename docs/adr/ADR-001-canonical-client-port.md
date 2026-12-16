# ADR-001: Keep business code on a canonical client port

- Status: Accepted
- Date: 2026-12-16

## Context

Provider payloads and response shapes change independently of application business logic. Direct provider SDK calls in business code would spread that coupling.

## Decision

Expose `LLMClient.generate(CanonicalRequest) -> CanonicalResponse` as the application boundary and keep provider payload translation in adapters.

## Alternatives

- Call provider-specific SDKs directly from business code.
- Use a single provider-shaped request type throughout the package.

## Consequences

- Business code can depend on canonical request/response types.
- Adapters own field mapping and response extraction.
- Provider-specific behavior still requires explicit adapter and contract tests.

## Evidence

See [`port.py`](../../src/llm_resilience/port.py), [`types.py`](../../src/llm_resilience/types.py), and the [POC scope](../POC.md).

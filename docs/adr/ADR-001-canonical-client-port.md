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
- The canonical port does not imply that providers support identical capabilities or have interchangeable operational behavior.

## Evidence

See [`port.py`](../../src/llm_resilience/port.py), [`types.py`](../../src/llm_resilience/types.py), the [in-house adapter](../../src/llm_resilience/inhouse_adapter.py), and the [POC scope](../POC.md). The local working tree also contains an Anthropic Messages adapter and shared contract tests; these demonstrate a second wire format locally, but are not evidence of live provider compatibility or inclusion in the default branch until merged.

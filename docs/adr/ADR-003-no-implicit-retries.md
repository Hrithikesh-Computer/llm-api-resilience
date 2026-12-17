# ADR-003: Do not retry provider calls implicitly

- Status: Accepted
- Date: 2026-12-16

## Context

The current transport can report timeouts, network errors, HTTP status errors, and invalid responses. A timeout does not establish whether the provider processed or billed a generation request. The transport exposes an advisory transient-error classifier, but it does not implement retry policy.

## Decision

Make one generation POST attempt per `generate` invocation. Normalize transport failures for the caller; do not retry automatically until retryability, idempotency, and provider-specific rate-limit behavior are defined and tested. `is_retryable_error` is advisory and does not mean a POST is safe to replay. Same-origin redirects remain a transport concern: on the tested Python runtime, a POST 301/302 is changed to GET and 307/308 POST-preserving redirects are rejected. The decision is no automatic generation retry, not a guarantee of exactly one HTTP exchange.

## Alternatives

- Retry every transient-looking error with a generic backoff.
- Hide failures behind a fallback response.

## Consequences

- Callers receive explicit failure categories and control any higher-level policy.
- Transient failures are not automatically recovered.
- A request may have been processed or billed before a timeout; callers must make their own risk decision before retrying.
- A future retry feature needs explicit tests for duplicate work, deadlines, and provider error semantics.
- There is no provider fallback or automatic failover.

## Evidence

See [`transport.py`](../../src/llm_resilience/transport.py), the [README resilience boundary](../../README.md#resilience-boundary), [`test_transport.py`](../../tests/test_transport.py), and the [failure-injection contract tests](../../tests/test_shared_provider_contract.py).

# ADR-003: Do not retry provider calls implicitly

- Status: Accepted
- Date: 2026-12-16

## Context

The current transport can report timeouts, network errors, HTTP status errors, and invalid responses. A timeout does not establish whether the provider processed a generation request.

## Decision

Make one provider call per `generate` invocation. Normalize transport failures for the caller; do not retry automatically until retryability, idempotency, and provider-specific rate-limit behavior are defined and tested.

## Alternatives

- Retry every transient-looking error with a generic backoff.
- Hide failures behind a fallback response.

## Consequences

- Callers receive explicit failure categories and control any higher-level policy.
- Transient failures are not automatically recovered.
- A future retry feature needs explicit tests for duplicate work, deadlines, and provider error semantics.

## Evidence

See [`transport.py`](../../src/llm_resilience/transport.py), the [README failure contract](../../README.md), and [`test_transport.py`](../../tests/test_transport.py).

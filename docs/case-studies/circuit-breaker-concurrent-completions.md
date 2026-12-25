# Case study: stale concurrent completions in a circuit breaker

## Problem statement

A circuit breaker can receive several requests while it is CLOSED. If one
request fails and crosses the configured failure threshold, the breaker moves
to OPEN. Other requests that were already in flight may still complete after
that transition.

The previous success path unconditionally reset the breaker to CLOSED. A
successful response from an older in-flight request could therefore undo a
newer OPEN decision and allow additional calls before the recovery timeout.

This is a concurrency correctness issue in the local synchronous wrapper. It
does not establish that a remote provider has this defect.

## State invariant

A completion may mutate breaker state only if it belongs to the same state
generation in which it started.

- A transition from OPEN to HALF_OPEN advances the generation before the
  recovery probe begins.
- A failure that opens the circuit advances the generation.
- Completions from an earlier generation still return or raise to their
  original caller, but cannot overwrite the newer breaker state.
- The HALF_OPEN state still admits only one recovery probe.
- No request is retried or replayed by this change.

## Reproduction scenario

The regression test, `test_late_success_cannot_close_circuit_after_concurrent_failure`,
uses two controlled threads:

1. Request A enters while the breaker is CLOSED and blocks before returning.
2. Request B enters while the breaker is CLOSED and raises a normalized
   `TransportTimeoutError`.
3. With a failure threshold of one, request B moves the breaker to OPEN.
4. Request A is released and returns successfully.
5. The breaker must remain OPEN, and a subsequent call must fail fast without
   invoking the underlying client.

Run the focused test with:

```bash
python -m pytest -q tests/test_circuit_breaker.py
```

The pull request's hosted CI result is the authoritative verification for the
proposed change. Do not describe this test as passing until that run completes
successfully.

## Design choice and trade-offs

A generation token is used instead of holding the breaker lock while calling
the underlying client. Holding the lock across network I/O would serialize
requests and make the breaker itself a throughput bottleneck. The generation
check keeps the critical section small and allows concurrent calls while
preventing stale completions from changing a newer state.

This remains an in-process breaker. It does not coordinate across processes,
provide distributed rate limiting, cancel in-flight calls, guarantee request
idempotency, or implement retries/fallback. The synchronous API and existing
failure classification remain unchanged.

## Evidence boundary

This case study documents a code-level race and a deterministic local
regression scenario. It is not a live-provider experiment, a production
incident report, a benchmark, or evidence of improved customer outcomes.

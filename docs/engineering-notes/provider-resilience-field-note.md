# Provider resilience without hidden retries

**Inspected baseline:** [`main` at `dacf7eedeaafa104d4a948dfebfa0f9918556289`](https://github.com/Hrithikesh-Computer/llm-api-resilience/commit/dacf7eedeaafa104d4a948dfebfa0f9918556289).

## Boundary

Business code depends on `LLMClient.generate(CanonicalRequest)`. Adapters translate provider-shaped payloads; the transport owns HTTPS, request/response bounds, timeouts, and normalized transport errors. Fake transports support offline contract tests. The repository README explicitly positions this as a proof of concept, not a production client or live provider validation.

## Failure policy

[ADR-003](../adr/ADR-003-no-implicit-retries.md) chooses one generation POST attempt per `generate` invocation. A timeout does not prove the provider did not process or bill the request. `is_retryable_error` is advisory, not permission to replay a generation request. No automatic fallback or failover is implemented.

The optional `CircuitBreakerLLMClient` is a fail-fast wrapper, not a retry mechanism:
- states: `closed`, `open`, `half_open`;
- only normalized `TransportError` failures count toward the threshold;
- after the recovery timeout, one caller may probe;
- concurrent probes are rejected;
- a successful probe closes and resets the breaker;
- late completions are guarded by state generations.

## Replay evidence

`tests/test_circuit_breaker.py` uses a manual clock and fake client to cover threshold opening, a successful recovery probe, failed probe reopening, and non-transport exceptions not counting as provider failures. `tests/test_transport.py` exercises request construction, authorization, transport errors, redirects, and response handling with a fake response seam.

Run the repository's documented offline checks:

```sh
make setup
make test
make eval
```

The evaluation uses fake transport; it is not a live-provider benchmark.

## Trade-offs and failure modes

| Event | Behavior | Caller responsibility |
|---|---|---|
| Timeout / network error | Normalize and surface; no automatic retry | Decide whether replay is safe for the business operation |
| Repeated transport failures | Optional breaker opens | Choose threshold and recovery timeout |
| Breaker open | Fail fast without provider call | Handle `CircuitBreakerOpenError` |
| Recovery interval elapsed | One half-open probe | Handle a failed probe and retry only under explicit caller policy |
| Provider capability absent | Capability policy rejects unsupported option | Avoid assuming all models share one feature set |

## Non-goals / open evidence

No tool execution, automatic retry, provider failover, live compatibility validation, production availability, latency, or cost benchmark is claimed. Live provider matrix: `PENDING_MEASUREMENT`.

## Proof anchors

- `src/llm_resilience/circuit_breaker.py`
- `src/llm_resilience/transport.py`
- `docs/adr/ADR-003-no-implicit-retries.md`
- `docs/architecture.mmd`
- `tests/test_circuit_breaker.py`
- `tests/test_transport.py`


## Portfolio and distribution links

- Portfolio case study: https://github.com/Hrithikesh-Computer/llm-api-resilience/blob/docs/provider-resilience-field-note-20261225/docs/engineering-notes/provider-resilience-field-note.md
- Review-only distribution derivatives: [Technical evidence drafts](https://github.com/Hrithikesh-Computer/Hrithikesh-Computer/blob/docs/verified-technical-writing-20261225/docs/distribution-drafts/TECHNICAL_EVIDENCE_DERIVATIVES.md). These are outlines, not published posts.


---

## Editorial provenance

This note is part of the Ritikesh Nimje engineering portfolio. It documents inspected repository artifacts; implementation authorship and third-party attribution remain governed by Git history and the repository's `LICENSE`/`NOTICE` files. The writing convention is consistent across projects: shipped behavior, failure boundary, verification, and open evidence.

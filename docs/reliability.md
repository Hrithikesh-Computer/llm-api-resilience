# Reliability Boundary

## Implemented

- A configurable positive finite per-operation HTTP timeout (30 seconds by default); this is not a total request deadline.
- Normalized HTTP status, timeout, network, invalid-response, and oversized-response errors.
- Advisory classification of timeout/network failures and HTTP 408, 429, and 5xx as transient; `is_retryable_error` does not mean replay is safe.
- Structured start, completion, and normalized-failure log events. Failure events include only error type and status code, not provider error bodies or prompt/response values.
- Capability-based field omission rather than sending unsupported parameters.
- An offline fake transport for deterministic adapter tests.
- An optional in-process circuit breaker with a configurable failure threshold, fail-fast OPEN state, and a single HALF_OPEN recovery probe. The PR #28 generation guard ensures completions from an older state generation cannot overwrite a newer OPEN/HALF_OPEN decision.

## Not implemented

- Automatic retries, exponential backoff, jitter, distributed circuit-breaker coordination, rate limiting, fallback providers, or graceful fallback responses.
- Request idempotency keys, duplicate-generation protection, or retry budgets.
- Cancellation, total request deadlines, or propagation of a caller cancellation token.
- Human review or tool execution; this package exposes a generation port only.

One `generate` call makes one provider request. A timeout does not establish whether the provider processed or billed the generation, so the caller receives an explicit failure rather than an automatic retry or success-shaped fallback. A 429 is classified as transient, but no rate limiter or `Retry-After` policy is implemented. No provider failover is performed. See [ADR-003](adr/ADR-003-no-implicit-retries.md).

## Future-work gate

Before adding retries, verify provider idempotency support and request-key
semantics; a retry after an ambiguous timeout can duplicate work and cost.
Then define bounded attempt/deadline budgets, provider-aware handling of 408,
429/`Retry-After`, and 5xx, exponential backoff with jitter, cancellation
behavior, and failure-injection tests. Circuit breaking, distributed circuit-breaker coordination, shared rate limiting, and provider
fallback require explicit operational requirements and state/health policy;
they are not implied by the transient classification. The in-process breaker
is fail-fast only and does not replay or cancel an in-flight request.


## Circuit-breaker concurrency boundary

The optional in-process breaker uses a state-generation token so that a late
completion from an older request generation cannot close a circuit after a
newer concurrent failure has opened it. The controlled regression case is
documented in [the concurrent completion case study](case-studies/circuit-breaker-concurrent-completions.md)
and is exercised by the focused circuit-breaker tests.

This is local thread-level state protection. It does not coordinate breaker
state across processes or hosts, and it does not establish live-provider
behavior or production traffic outcomes. The generation-guard change is merged in [PR #28](https://github.com/Hrithikesh-Computer/llm-api-resilience/pull/28). The post-merge [Security run #51799639171](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/runs/51799639171) passed pytest, the offline evaluation command, Ruff, mypy, dependency audit, SBOM, Gitleaks, and CodeQL. These checks do not establish live-provider behavior or production traffic outcomes.

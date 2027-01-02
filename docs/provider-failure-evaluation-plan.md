# Issue #37 — controlled provider-failure evaluation plan

**Version:** 0.1  
**Status:** Evaluation design; no new provider-failure results claimed  
**Scope:** Offline deterministic adapter fixtures. Live provider tests remain opt-in, cost-bounded, and separate.

## 1. Evaluation question

Under a frozen canonical request/response contract, how consistently do configured adapters classify and expose provider failures, and what retry/fallback behavior is permitted without risking unbounded cost or duplicate side effects?

Do not assume all failures are retryable. An ambiguous transport failure after a request may have reached a provider is not proof that the provider did not process or bill it.

## 2. Frozen scenario matrix

| Class | Required fixture cases |
|---|---|
| Transport | connect failure before send; timeout before send; timeout after possible send; connection reset; TLS/configuration failure |
| HTTP/provider response | 429 with Retry-After; 5xx; 4xx validation; authentication failure; malformed JSON; unexpected schema |
| Capability | unsupported structured output; unsupported tool calling; unsupported streaming; model unavailable |
| Streaming | interruption before first chunk; interruption mid-stream; malformed event; missing terminal event; cancellation |
| Recovery | provider recovers after transient error; retry budget exhausted; fallback unavailable; fallback capability mismatch |

Every fixture must state whether the request may have reached the provider, whether the operation is safe to retry, and whether a stable idempotency contract exists.

## 3. Required per-case outputs

Record adapter and fixture identifier; normalized error category and safe provider status/code; may-have-been-sent classification; retry decision/reason/attempt/budget; timeout/deadline budget and elapsed time; Retry-After interpretation; fallback provider and capability compatibility; idempotency/replay decision; caller-visible result contract; seed, Python version, OS, lock hash and commit SHA.

Never store API keys, authorization headers, raw prompts, customer payloads or provider response bodies in committed fixtures or artifacts.

## 4. Retry and fallback policy requirements

Define retryable categories by provider and transport phase; maximum attempts and total deadline; exponential backoff and jitter; Retry-After handling; cancellation; duplicate/billing risk; idempotency key semantics; fallback eligibility based on required capabilities; and circuit-breaker interaction.

Default to no automatic replay when the request may have been processed and no provider-supported idempotency guarantee exists.

## 5. Metrics and analysis

Report per adapter and failure class: classification match; false-retry count; missed-retry count; attempt distribution; timeout/deadline compliance; fallback compatibility; caller-visible contract stability; and local elapsed-time median/p95 separated from provider latency.

Do not headline one aggregate accuracy number. False retries and missed retries have different consequences.

## 6. Reproducibility

1. Freeze fixtures and expected classifications before execution.
2. Run offline with fake transports; no credentials required.
3. Emit JSONL plus commit, lock, scenario and runner hashes, command, OS and Python version.
4. Preserve failures and exceptions.
5. Run from a clean checkout and compare output hashes.
6. Keep live provider observations separate, opt-in, and explicitly cost-bounded with region, provider/model version, date, request shape and sample count.

## 7. Threats to validity

- Fake transports do not establish live provider behavior or real network timing.
- A coarse taxonomy can hide provider-specific distinctions.
- Retry safety depends on transport phase, idempotency semantics and application side effects.
- A local circuit breaker does not establish distributed coordination.
- Finite fixtures do not estimate real-world failure prevalence.

## 8. Completion gates

- [ ] Frozen fixture corpus covers all scenario classes.
- [ ] Retry-safety contract distinguishes definitely-not-sent from may-have-been-processed.
- [ ] Timeout, retry ceiling, cancellation and Retry-After tests pass.
- [ ] Fallback checks capability compatibility.
- [ ] Machine-readable results and environment manifest are generated.
- [ ] Clean-checkout reproduction succeeds.
- [ ] Live calls remain opt-in and cost-bounded.
- [ ] Documentation claims match measured offline evidence only.

**Current status:** plan only. No automatic retry policy, provider fallback, distributed breaker or live-provider performance result is claimed by this document.
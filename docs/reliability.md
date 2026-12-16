# Reliability Boundary

## Implemented

- A fixed 30-second HTTP timeout and normalized status, timeout, network, and invalid-response errors.
- Capability-based field omission rather than sending unsupported parameters.
- An offline fake transport for deterministic adapter tests.

## Not implemented

- Automatic retries, exponential backoff, circuit breaking, rate limiting, fallback providers, or graceful fallback responses.
- Request idempotency keys or duplicate-generation protection.
- Human review or tool execution; this package exposes a generation port only.

One `generate` call makes one provider request. A timeout does not establish whether the provider processed the request, so the caller receives an explicit failure rather than an automatic retry or success-shaped fallback. See [ADR-003](adr/ADR-003-no-implicit-retries.md).

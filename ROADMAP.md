# Roadmap

This roadmap describes evidence gates, not delivery dates. Planned work is not
an implemented capability.

## Milestone 1 — Vendor boundary and adapter contracts (Complete)

- Keep application-facing types and the transport port independent of wire
  format.
- Exercise request mapping, forbidden-field handling, and response
  normalization offline.
- Evidence: `src/llm_resilience/`, `tests/`, and
  [the architecture](docs/architecture.mmd).

## Milestone 2 — Reproducible offline evaluation (Complete)

- Run a small deterministic contract set without provider calls.
- Report the measured scope and leave model quality, cost, and latency
  unmeasured unless a suitable experiment is added.
- Evidence: [evaluation cases](evals/cases.json) and
  [evaluation report](docs/evaluations.md).

## Milestone 3 — Verify a provider contract (Deferred)

- Select a provider and model before claiming compatibility.
- Add opt-in tests only with a documented, approved environment and
  secret-safe handling.
- Record provider/model versions and distinguish observed behavior from
  illustrative capability profiles.

## Milestone 4 — Reliability controls (Deferred)

- Consider retries with backoff, circuit breaking, rate limits, fallback,
  idempotency, and redaction only against explicit requirements.
- Implement each control with bounded behavior, tests, and updated threat and
  reliability documentation before describing it as present.
- Do not infer production readiness from a passing adapter-contract suite.

# ADR-002: Gate translated parameters on explicit capabilities

- Status: Accepted
- Date: 2026-12-16

## Context

Models and API surfaces differ in supported parameters. Assuming that a parameter works because another model accepts it can silently change request behavior.

## Decision

Resolve model aliases through the capability registry and pass optional or vendor-specific parameters only when the selected profile explicitly marks them as supported. Drop and log unsupported or reserved fields instead of guessing.

## Alternatives

- Pass every supplied parameter and rely on the provider to reject unsupported ones.
- Use one global capability list for all models.

## Consequences

- Capability changes are visible in configuration and adapter behavior.
- Incorrect or stale profiles can still cause dropped options; the registry is illustrative until verified against providers.
- Tests must cover override precedence and dropped-field logging.

## Evidence

See [`policy.py`](../../src/llm_resilience/policy.py), [`inhouse_adapter.py`](../../src/llm_resilience/inhouse_adapter.py), and [`test_capability_registry.py`](../../tests/test_capability_registry.py).

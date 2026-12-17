# POC: Vendor Change Isolation

## Scope

Use one chat completion use case with token limit, creativity, reasoning effort, and JSON-schema output. Exercise a standard model and a reasoning model with different capability profiles.

## Offline exercises

1. Translate canonical input through the in-house, LiteLLM-compatible, and GoModel-compatible adapter shapes.
2. Run golden-file tests against expected vendor payloads.
3. Simulate renamed fields, removed parameters, and new parameters.
4. Simulate an adopted-tool stale table: the tool claims temperature is supported while the override says it is unsupported.
5. Record exactly which files change for every simulated event.
6. Exercise an Anthropic Messages-shaped adapter with deterministic fixtures
   against the same canonical request and response types.

## Pass criteria

- Business-code diff: zero lines.
- Model alias swap: config-only change.
- Maximum affected files: two; stale-table fix: override file only.
- Every dropped or remapped parameter has an observable log event containing alias and concrete model.
- Both candidates implement the same `LLMClient` port.

## Decision rule

Adopt LiteLLM or GoModel if the override fixes stale-table behavior without a tool code change and the maintenance cost is lower than the in-house implementation. Otherwise retain the thin in-house adapter. Prefer fewer key-holding components where choices otherwise pass.

# Evidence ledger â€” llm-api-resilience

This ledger records local evidence for the checkout that generated it; it may
not describe the public default branch or an unmerged change. Consult the
[public Security workflow history](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/workflows/security.yml)
for remote status. Offline adapter tests do not establish live provider
compatibility.

Maturity levels describe the checked-in evidence for each claim, not general
software quality: **L0** proposed but not implemented; **L1** exercised by
local automated tests; **L2** repeatable, bounded local evidence; **L3**
validated in a representative non-production environment. No L3 claim is
made here.

| Claim | Evidence | Maturity | Last verified |
|---|---|---:|---|
| Business code uses a canonical request/client/response boundary; capability profiles constrain field mapping and reserved vendor options cannot be overridden. | [canonical types](../src/llm_resilience/types.py), [client port](../src/llm_resilience/port.py), [adapter](../src/llm_resilience/inhouse_adapter.py), [policy](../src/llm_resilience/policy.py), [tests](../tests/) | L1 | 2026-12-16; source and tests reviewed |
| The HTTP transports require HTTPS, permit only same-origin HTTPS redirects, apply a configurable per-operation timeout (30 seconds by default), cap request and response bodies at 1 MiB, and normalize selected network, status, and response failures; requests are not retried. | [transport](../src/llm_resilience/transport.py), [Anthropic transport](../src/llm_resilience/anthropic_transport.py), [transport tests](../tests/test_transport.py), [README resilience boundary](../README.md#resilience-boundary) | L1 | 2026-12-17; redirect, timeout, bounded-body, and failure cases tested locally |
| The offline adapter evaluation covers three translation/normalization cases using a fake transport; it does not measure model quality, live compatibility, cost, or provider latency. | [evaluation cases](../evals/cases.json), [evaluation runner](../scripts/run_evals.py), [evaluation report](./evaluations.md) | L1 | 2026-12-16; evaluation scope reviewed |
| The client makes one provider request per `generate` call and does not implement retries, backoff/jitter, rate limiting, cancellation, duplicate-request protection, or provider fallback. An optional in-process circuit breaker opens after a configurable normalized-transport-failure threshold and admits one half-open probe; the PR #28 generation guard prevents stale completions from overwriting a newer state. | [README resilience boundary](../README.md#resilience-boundary), [circuit breaker](../src/llm_resilience/circuit_breaker.py), [concurrent completion case study](./case-studies/circuit-breaker-concurrent-completions.md), [reliability notes](./reliability.md), [ADR-003](./adr/ADR-003-no-implicit-retries.md) | L2 | 2026-12-25; merged in [PR #28](https://github.com/Hrithikesh-Computer/llm-api-resilience/pull/28); the post-merge [Security run #51799639171](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/runs/51799639171) passed, including pytest and the offline evaluation command. This remains an in-process local implementation. |
| The architecture identifies caller messages, illustrative profiles, and provider responses as untrusted, and shows no tool-execution path in this package. | [architecture source](architecture.mmd), [README architecture](../README.md#architecture), [threat model](threat-model.md) | L1 | 2026-12-16; diagram and implementation boundary reviewed |
| The README failure table maps registry and transport behaviors to tests while explicitly leaving prompt-injection and output validation to integrating applications. | [failure table](../README.md#how-this-fails), [registry tests](../tests/test_capability_registry.py), [translator tests](../tests/test_translators.py), [transport tests](../tests/test_transport.py) | L1 | 2026-12-16; tests and control limits reviewed |
| Canonical messages and optional scalar fields are runtime-validated, tool-execution options are blocked, and malformed provider choices are rejected rather than normalized into success. | [request validation](../src/llm_resilience/types.py), [adapter](../src/llm_resilience/inhouse_adapter.py), [translator tests](../tests/test_translators.py) | L2 | 2026-12-17; focused adversarial cases passed locally |
| Canonical request and response dataclasses deeply freeze nested list/dict values, snapshot constructor inputs, remain list/dict-compatible, provide plain JSON dictionaries, and support equality and hashing. | [canonical value objects](../src/llm_resilience/types.py), [value-object tests](../tests/test_value_objects.py), [README guarantees](../README.md#canonical-value-object-guarantees) | L2 | 2026-12-17; mutation, aliasing, serialization, equality, and hashing cases passed locally |
| The default-branch Anthropic Messages adapter demonstrates canonical request/response and provider-specific request/response separation with deterministic fixtures; no live provider call or credential is used. | [Anthropic adapter](../src/llm_resilience/anthropic_adapter.py), [Anthropic transport](../src/llm_resilience/anthropic_transport.py), [shared contract tests](../tests/test_shared_provider_contract.py), [transport tests](../tests/test_transport.py) | L1 | 2026-12-17; merged on `main` at `f77184391aacbdb94ef6caaf672d86d675d4481d` and covered by remote security run #8 |
| A provider-independent parametrized contract suite runs identical canonical request, response, usage, finish reason, malformed response, timeout, transport-error, unsupported-capability, and retryability cases against the adapter implementations; provider-specific mappings remain separate fixtures. It does not establish live provider compatibility. | [shared contract tests](../tests/test_shared_provider_contract.py), [transport error policy](../src/llm_resilience/transport.py), [provider-specific tests](../tests/test_shared_provider_contract.py) | L1 | 2026-12-25; 260 tests passed on the merged PR #28 head in [post-merge Security run #51799639171](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/runs/51799639171) |
| Serialized requests have an exact 1 MiB UTF-8 JSON limit enforced before any transport call and again before HTTP I/O; HTTP responses have the same maximum, and prompt and response content are absent from parameter logs. | [transport](../src/llm_resilience/transport.py), [transport tests](../tests/test_transport.py), [translator tests](../tests/test_translators.py) | L2 | 2026-12-17; exact-boundary, over-limit, and log-probe tests passed locally |
| The security workflow defines pytest, Ruff, mypy, `pip-audit`, CodeQL, Gitleaks, and SPDX SBOM checks using locked dependencies and pinned actions. | [security workflow](../.github/workflows/security.yml), [uv lock](../uv.lock), [remote Security runs](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/workflows/security.yml) | L1 | 2026-12-17; configuration reviewed; this checkout's changes require their own remote run |
| The fixed offline adapter dataset, seeded runner, 1.0 success threshold, and failure taxonomy provide a reproducible contract gate; latency/cost remain explicitly unmeasured. | [evaluation report](evaluations.md), [fixed cases](../evals/cases.json), [regression runner](../scripts/run_evals.py), [security workflow](../.github/workflows/security.yml) | L2 | 2026-12-25; 3/3 offline cases passed at threshold 1.0 in [post-merge Security run #51799639171](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/runs/51799639171) |
| The offline demo is default; real-provider mode requires explicit environment variables, and structured logs include trace IDs plus token usage but exclude prompt/response content. | [demo](../scripts/demo.py), [observability notes](observability.md), [adapter logging](../src/llm_resilience/logging.py), [canonical response types](../src/llm_resilience/types.py) | L1 | 2026-12-25; 260 tests and 3/3 offline evaluation cases passed in the post-merge [Security run #51799639171](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/runs/51799639171) |
| The repository defines adapter-specific decision, review, test, and trade-off principles plus PR/issue risk checklists and a focused good-first-issue onboarding path. | [principles](PRINCIPLES.md), [contributing](../CONTRIBUTING.md), [PR template](../.github/PULL_REQUEST_TEMPLATE.md), [issue templates](../.github/ISSUE_TEMPLATE/) | L1 | 2026-12-16; artifacts reviewed locally |
| Related-project navigation links the reasoning and median repositories and shows the agent-system repository as a broader, unintegrated reliability context. | [Related Projects](../README.md#related-projects) | L1 | 2026-12-16; README links and non-integration boundary reviewed |

## Latest automated verification

Run `make evidence` in the local checkout to refresh these checks. The following
results are local measurements and remain separate from remote workflow status.

<!-- evidence-status:start -->
| Check | Result | Last verified |
|---|---|---|
| Tests | 234 passed in 0.76s | 2026-12-17 |
| Coverage | not run | 2026-12-17 |
| Ruff | PASS (lint and format for affected source and tests) | 2026-12-17 |
| Dependency audit | not configured (pip-audit unavailable) | 2026-12-17 |
<!-- evidence-status:end -->

Current request-validation verification:

- Date/time: 2026-12-17 16:25 +05:30
- `\.venv\Scripts\python.exe -m pytest tests/test_shared_provider_contract.py tests/test_transport.py -q`: 186 passed in 0.60s
- `\.venv\Scripts\python.exe -m ruff check src/llm_resilience/types.py src/llm_resilience/transport.py tests/test_shared_provider_contract.py tests/test_transport.py`: passed
- `\.venv\Scripts\python.exe -m ruff format --check src/llm_resilience/types.py src/llm_resilience/transport.py tests/test_shared_provider_contract.py tests/test_transport.py`: passed
- `\.venv\Scripts\python.exe -m mypy src/llm_resilience/types.py src/llm_resilience/inhouse_adapter.py src/llm_resilience/anthropic_adapter.py`: no issues found
- Coverage and dependency audit were not run.

Earlier local verification record (from the separate checkout noted below):

- Commit at test time: `6bff708c0410a95f44cb0e740ee7d26462df9796`
- Date/time: `2026-12-17 14:35:56 +05:30`
- Earlier command from repository root: `.\.venv\Scripts\python.exe -m pytest`
- Result: `234 passed in 0.76s`
- Environment: Windows 11 `10.0.26300-SP0`; Python `3.14.6`; pytest `9.2.0`
- Checkout: branch `docs/llm-readme`, dirty. The SHA identifies the base `HEAD`;
  the test run included uncommitted working-tree changes and is not evidence
  for the remote default branch.
- The Anthropic adapter and shared tests demonstrate a second wire format in
  this local run. The adapter is also merged on `main`; remote
  verification remains separate from live provider compatibility.

# Evidence ledger — llm-api-resilience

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
| The HTTP transport requires HTTPS, permits only same-origin HTTPS redirects, applies a fixed timeout, caps request and response bodies at 1 MiB, and normalizes selected network, status, and response failures; requests are not retried. | [transport](../src/llm_resilience/transport.py), [transport tests](../tests/test_transport.py), [README non-goals](../README.md#limitations-and-non-goals) | L1 | 2026-12-17; redirect and bounded transport cases tested locally |
| The offline adapter evaluation covers three translation/normalization cases using a fake transport; it does not measure model quality, live compatibility, cost, or provider latency. | [evaluation cases](../evals/cases.json), [evaluation runner](../scripts/run_evals.py), [evaluation report](./evaluations.md) | L1 | 2026-12-16; evaluation scope reviewed |
| The proof of concept does not implement retries, circuit breaking, rate limiting, fallback, secret management, or distributed tracing. | [README limitations](../README.md#limitations-and-non-goals), [reliability notes](./reliability.md), [observability notes](./observability.md) | L0 | 2026-12-16; gaps documented, behavior not implemented |
| The architecture identifies caller messages, illustrative profiles, and provider responses as untrusted, and shows no tool-execution path in this package. | [architecture source](architecture.mmd), [README architecture](../README.md#architecture), [threat model](threat-model.md) | L1 | 2026-12-16; diagram and implementation boundary reviewed |
| The README failure table maps registry and transport behaviors to tests while explicitly leaving prompt-injection and output validation to integrating applications. | [failure table](../README.md#how-this-fails), [registry tests](../tests/test_capability_registry.py), [translator tests](../tests/test_translators.py), [transport tests](../tests/test_transport.py) | L1 | 2026-12-16; tests and control limits reviewed |
| Canonical messages and optional scalar fields are runtime-validated, tool-execution options are blocked, and malformed provider choices are rejected rather than normalized into success. | [request validation](../src/llm_resilience/types.py), [adapter](../src/llm_resilience/inhouse_adapter.py), [translator tests](../tests/test_translators.py) | L2 | 2026-12-17; focused adversarial cases passed locally |
| Serialized requests have an exact 1 MiB UTF-8 JSON limit enforced before any transport call and again before HTTP I/O; HTTP responses have the same maximum, and prompt and response content are absent from parameter logs. | [transport](../src/llm_resilience/transport.py), [transport tests](../tests/test_transport.py), [translator tests](../tests/test_translators.py) | L2 | 2026-12-17; exact-boundary, over-limit, and log-probe tests passed locally |
| The security workflow defines pytest, Ruff, mypy, `pip-audit`, CodeQL, Gitleaks, and SPDX SBOM checks using locked dependencies and pinned actions. | [security workflow](../.github/workflows/security.yml), [uv lock](../uv.lock), [remote Security runs](https://github.com/Hrithikesh-Computer/llm-api-resilience/actions/workflows/security.yml) | L1 | 2026-12-17; configuration reviewed; this checkout's changes require their own remote run |
| The fixed offline adapter dataset, seeded runner, 1.0 success threshold, and failure taxonomy provide a reproducible contract gate; latency/cost remain explicitly unmeasured. | [evaluation report](evaluations.md), [fixed cases](../evals/cases.json), [regression runner](../scripts/run_evals.py), [security workflow](../.github/workflows/security.yml) | L2 | 2026-12-16; 3/3 cases passed at threshold 1.0 |
| The offline demo is default; real-provider mode requires explicit environment variables, and structured logs include trace IDs plus token usage but exclude prompt/response content. | [demo](../scripts/demo.py), [observability notes](observability.md), [adapter logging](../src/llm_resilience/logging.py), [canonical response types](../src/llm_resilience/types.py) | L1 | 2026-12-17; mocked demo reviewed, 60-test suite passed locally |
| The repository defines adapter-specific decision, review, test, and trade-off principles plus PR/issue risk checklists and a focused good-first-issue onboarding path. | [principles](PRINCIPLES.md), [contributing](../CONTRIBUTING.md), [PR template](../.github/PULL_REQUEST_TEMPLATE.md), [issue templates](../.github/ISSUE_TEMPLATE/) | L1 | 2026-12-16; artifacts reviewed locally |
| Related-project navigation links the reasoning and median repositories and shows the agent-system repository as a broader, unintegrated reliability context. | [Related Projects](../README.md#related-projects) | L1 | 2026-12-16; README links and non-integration boundary reviewed |

## Latest automated verification

Run `make evidence` in the local checkout to refresh these checks. The following
results are local measurements and remain separate from remote workflow status.

<!-- evidence-status:start -->
| Check | Result | Last verified |
|---|---|---|
| Tests | 60 passed in 1.04s | 2026-12-17 |
| Coverage | 95.67% statement coverage | 2026-12-17 |
| Ruff | PASS | 2026-12-17 |
| Dependency audit | not configured (pip-audit unavailable) | 2026-12-17 |
<!-- evidence-status:end -->

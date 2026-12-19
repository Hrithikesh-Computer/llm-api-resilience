# Offline Adapter Contract Evaluation

This evaluation checks request translation and response normalization with the repository's `FakeTransport`. It does **not** call a model or measure answer quality.

## Reproduce

Requires the locked development setup: `make setup`, then run `make eval`.
The cases are defined in [`evals/cases.json`](../evals/cases.json), and the
runner uses the real capability registry and adapter with a fake provider
response.

The fixed dataset is deterministic. The runner supports seeded repetitions and
reports success rate, population variance, failure categories, and explicitly
unmeasured latency/cost fields.

## Regression Gate

The runner accepts an optional threshold:

```powershell
python scripts/run_evals.py 1.0
```

CI uses a threshold of `1.0`; any deterministic contract case failure exits non-zero.

## Walkthrough: trace one canonical request

The following path is the quickest way to understand the adapter boundary without credentials or network access:

1. Read the canonical request and response models in `src/llm_resilience/`.
2. Inspect the client port and the selected adapter. Business code should depend on the canonical interface, not a provider-specific payload.
3. Inspect `config/capabilities.json` and confirm which optional fields are permitted for the selected illustrative profile.
4. Follow the adapter's translation into the provider-shaped request.
5. Run `make test` and `make eval`. The tests use a fake transport, so the run is deterministic and offline.
6. Inspect the normalized response and typed failure cases. Confirm that an HTTP failure or timeout is surfaced rather than silently retried.

| Step | Inspect | Verification question |
|---|---|---|
| Canonical contract | Request/response models | Are provider-specific fields absent from business code? |
| Capability selection | Capability registry | Are unsupported options explicitly gated? |
| Translation | Provider adapter | Are canonical fields mapped deliberately? |
| Transport | HTTP transport and fake transport | Are HTTPS, redirect, size and timeout boundaries enforced? |
| Normalization | Response/error mapping | Are malformed responses rejected? |

**Boundary:** this walkthrough verifies the repository's offline adapter contract only. It does not call OpenAI, Anthropic, LiteLLM or GoModel, and does not establish live compatibility or answer quality.

## Results

| Evaluation slice | Result | Failure modes exercised | Provider cost / latency |
|---|---:|---|---|
| Standard profile and supported-field mapping | 1/1 passed | Incorrect model alias or canonical-to-provider field mapping | Not measured; fake transport |
| Reasoning profile and unsupported-field dropping | 1/1 passed | Unsupported temperature forwarded or reasoning effort omitted | Not measured; fake transport |
| Reserved vendor-option handling and response normalization | 1/1 passed | Reserved request fields overwritten or canonical response not produced | Not measured; fake transport |
| **Total** | **3/3 passed (100%)** | No failures in this local contract set | No provider calls; cost and model latency unavailable |

Seeded runs, variance, failure categories, fake latency, and provider cost are represented explicitly by the JSON result. Provider cost remains `null` until an externally configured and measured live provider is used.

This is a deterministic adapter contract result, not a model-quality or live-provider success rate. Expand the set with real-provider cases only after provider contracts, data handling, budget, and evaluation criteria are approved.

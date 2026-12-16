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

## Results

| Evaluation slice | Result | Failure modes exercised | Provider cost / latency |
|---|---:|---|---|
| Standard profile and supported-field mapping | 1/1 passed | Incorrect model alias or canonical-to-provider field mapping | Not measured; fake transport |
| Reasoning profile and unsupported-field dropping | 1/1 passed | Unsupported temperature forwarded or reasoning effort omitted | Not measured; fake transport |
| Reserved vendor-option handling and response normalization | 1/1 passed | Reserved request fields overwritten or canonical response not produced | Not measured; fake transport |
| **Total** | **3/3 passed (100%)** | No failures in this local contract set | No provider calls; cost and model latency unavailable |

Seeded runs, variance, failure categories, fake latency, and provider cost are represented explicitly by the JSON result. Provider cost remains `null` until an externally configured and measured live provider is used.

This is a deterministic adapter contract result, not a model-quality or live-provider success rate. Expand the set with real-provider cases only after provider contracts, data handling, budget, and evaluation criteria are approved.

# POT: Live Drift and Failure Testing

## Live contract test

Run nightly with explicit API credentials. For each model and API surface:

- Send a minimal request.
- Send one request for each supported parameter.
- Send one request for each unsupported parameter.
- Compare vendor behavior with the owned capability record and adopted-tool table.
- Alert or fail the test on disagreement.

## Failure injection

Verify classification and policy for 400 unsupported parameters, 429, 5xx, timeout, malformed/truncated JSON, and unknown response fields.

## Recording and rollout

- Record real response fixtures and review diffs manually before refreshing expectations.
- Preserve unknown response fields in raw passthrough.
- Canary model aliases and compare latency, cost, error rate, and output validity.
- Run fixed-prompt quality evaluations independently of call-level compatibility.

## Dependency review

Pin versions, review advisories, restrict gateway network access, and scope provider keys. Record the review outcome before production use.

## Pass criteria

- Seeded registry drift is detected within one nightly run.
- Every injected failure has the specified classification and policy outcome.
- Canary remains within pre-agreed thresholds set by the team.
- Dependency versions and advisories are documented.
- Parameter translation overhead is measured and visible alongside network latency.

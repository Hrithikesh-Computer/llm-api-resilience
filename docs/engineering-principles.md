# Engineering Principles

## Decide

- Keep business code on canonical request/response types and explicit
  transport interfaces; put vendor translation at the adapter boundary.
- Prefer explicit capability data over guessing which parameters a provider
  accepts.
- Keep the implementation small until a measured requirement justifies a new
  reliability mechanism.

## Review and test

- Test request translation and response normalization with deterministic fake
  transports before considering live-provider checks.
- Make evaluation scope explicit: adapter contract results are not model
  quality, provider compatibility, or production reliability results.
- Treat timeouts, retries, rate limits, circuit breakers, fallback, least
  privilege, and redaction as controls only when code and tests demonstrate
  them. Keep missing controls visible.
- Never place credentials or private prompts in source, tests, logs, or issue
  reports.

## Keep the work reproducible

- Use the locked test environment and offline evaluation cases by default.
- Make live provider tests opt-in and document the provider/model contract they
  verify before adding them.
- Tie claims to source, tests, and recorded evaluation results.

## Version and release

Use semantic versions (`MAJOR.MINOR.PATCH`) for releases and matching `vX.Y.Z`
Git tags. Update `CHANGELOG.md` from verified changes. Create a release only
from a reviewed, clean commit; the package version in `pyproject.toml` does not
by itself mean a GitHub release exists.

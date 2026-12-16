# Contributing

## Scope and evidence

Keep changes focused on the canonical client boundary, capability mapping,
transport behavior, offline evaluation, or documentation of this proof of
concept. Read [Engineering Principles](docs/engineering-principles.md) and
[ROADMAP.md](ROADMAP.md) before proposing broader work.

Do not describe a proposed control as implemented. Retries, circuit breaking,
rate limiting, fallback, idempotency, and redaction need code and tests before
they can be claimed as present. Do not include provider credentials, private
prompts, or customer data in source, tests, logs, or public issues.

## Setup and checks

Use GNU Make and uv with the locked development environment:

```text
make setup
make test
make lint
make eval
```

The evaluation runner uses fake transports and makes no provider calls. If a
change affects translation or response normalization, add a focused
deterministic test and update the evaluation cases when appropriate. Keep
provider-specific tests opt-in and document their assumptions before adding
them.

## Pull requests

- State the behavior and evidence supporting the change.
- Update documentation and limitations when behavior or claims change.
- Report tests and evaluations actually run; do not imply live provider
  compatibility from offline tests.
- Keep secrets and external service access out of default checks.

## Versioning and releases

Use semantic versions (`MAJOR.MINOR.PATCH`) and matching `vX.Y.Z` tags for
releases. Update [CHANGELOG.md](CHANGELOG.md) from verified changes, and tag
only a reviewed, clean commit. The version in `pyproject.toml` is not evidence
of a published release.

## Good first issues

Start with an issue labeled `good-first-issue` that targets a focused fake-
transport test, documentation gap, or evaluation fixture. Read
`docs/PRINCIPLES.md`, `ROADMAP.md`, and `docs/threat-model.md` before changing
security or reliability behavior. The issue should name the exact test or
`make eval` command that proves the change.

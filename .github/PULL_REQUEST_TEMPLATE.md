## Summary

Describe the adapter, reliability, evaluation, or documentation change.

## Verification

- [ ] `make test` passes.
- [ ] `make lint` passes.
- [ ] `make eval` passes when request/response behavior changes.
- [ ] Tests use a fake transport unless an approved opt-in provider test is
      explicitly required.
- [ ] Documentation distinguishes implemented controls from gaps.

## Security and evidence

- [ ] No credentials, private prompts, or customer data are included.
- [ ] Claims are backed by source, tests, or reproducible evaluation results.
- [ ] Cost, latency, and model-quality claims are omitted unless measured.

## Risk and review

- [ ] Input, output, timeout, and fallback behavior is explicit.
- [ ] Tool and secret-handling risks are addressed.
- [ ] Missing controls remain labeled as gaps rather than implemented.
- [ ] Offline and live-provider evidence are distinguished.

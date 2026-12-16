---
name: Capability or reliability proposal
about: Propose a bounded adapter, capability, or reliability change
title: ""
assignees: ""
---

## Requirement

What concrete adapter or reliability problem does this address?

## Proposed behavior

State the request/response contract and expected failure behavior.

## Evidence and risk

Describe tests or a reproducible evaluation that could validate the change,
including provider assumptions, security implications, and failure modes.

## Existing gap

Identify related controls that remain unimplemented; do not assume retries,
fallback, circuit breaking, or redaction already exist.

## Risk checklist

- [ ] Prompt-injection and secret-handling implications are considered.
- [ ] Provider/model assumptions are stated.
- [ ] Cost, latency, or model-quality claims have a reproducible basis.
- [ ] The proposal preserves opt-in live-provider behavior.

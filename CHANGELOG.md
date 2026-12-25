# Changelog

Notable changes are listed here. Entries remain under `Unreleased` until a
reviewed semantic-version release is created.

## Unreleased

### Documentation

- Corrected the evidence and reliability documentation to reference merged generation-guard PR #28 and its post-merge verification run; the implementation remains in-process and does not establish live-provider compatibility or production traffic outcomes.

### Developer experience

- Added the canonical light Streamlit theme to the resilience lab, aligning its canvas, surfaces, text, and primary accent with the shared portfolio tokens. This is a presentation-only change; provider and transport behavior are unchanged. ([PR #27](https://github.com/Hrithikesh-Computer/llm-api-resilience/pull/27), [commit](https://github.com/Hrithikesh-Computer/llm-api-resilience/commit/f223b022cbae304ef76e46d2d6ae1de41aef2dc5))

### Added

- Architecture, ADR, threat-model, observability, and reliability
  documentation.
- A deterministic offline adapter-contract evaluation set and runner.
- A locked development environment, contribution guidance, and release
  principles.
- A canonical principles document, stronger PR/issue risk checklists, and a
  good-first-issue onboarding path.

# LLM API Resilience POC

- Use Python 3.11+, type hints, and stdlib-first dependencies.
- Business code may depend only on `LLMClient` and canonical types.
- Keep vendor payloads inside adapters and capability policy in `config/capabilities.json`.
- Override records must take precedence over adopted-tool capability tables.
- Log every dropped, renamed, or remapped parameter with alias and concrete model.
- Do not assume parameter support: document uncertainty and add a contract-test TODO.
- Keep tests offline by default; live API tests require explicit opt-in.

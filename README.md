# LLM API Resilience

A proof-of-concept for isolating business code from vendor wire formats and model capability changes.

## Architecture

Business code depends on `LLMClient.generate(CanonicalRequest)`. Adapters translate canonical requests using a versioned capability registry. Vendor payloads and provider response shapes remain outside business code.

## Run tests

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m pytest
```

## Key files

- `src/llm_resilience/types.py`: canonical request and response types
- `src/llm_resilience/port.py`: business-facing LLM port
- `src/llm_resilience/policy.py`: capability registry
- `config/capabilities.json`: owned capability override configuration
- `src/llm_resilience/inhouse_adapter.py`: thin vendor adapter
- `src/llm_resilience/litellm_adapter.py`: candidate adopted-tool shape
- `src/llm_resilience/gomodel_adapter.py`: candidate gateway shape

## POC and POT

See `docs/POC.md` and `docs/POT.md`. Live API testing is intentionally disabled by default.

## Rules

- No vendor fields in business code or prompt records.
- Capability overrides take precedence over third-party tables.
- Every dropped or remapped parameter is logged with alias and concrete model.
- Model swaps require a configuration change, not a business-code deployment.

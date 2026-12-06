# LLM API Resilience

A proof-of-concept for isolating business code from vendor wire formats and model capability changes. The implementation is intentionally small and is not production-ready.

## Architecture

Business code depends on `LLMClient.generate(CanonicalRequest)`. Adapters translate canonical requests using a versioned capability registry. Vendor payloads and provider response shapes remain outside business code.

## Run tests

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m pytest
```

## Usage

Set `LLM_PROVIDER_URL` to an OpenAI-compatible API base URL and `LLM_API_KEY` to a provider key. `.env.example` documents the expected environment variables but is not loaded automatically. The request path below is assembled at the application boundary; business logic can depend on the `LLMClient` port and canonical request/response types.

```python
import os

from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import HttpTransport
from llm_resilience.types import CanonicalRequest

registry = CapabilityRegistry("config/capabilities.json")
transport = HttpTransport(
	os.environ["LLM_PROVIDER_URL"],
	os.environ["LLM_API_KEY"],
)
client = InHouseChatAdapter(
	transport,
	registry,
	os.environ.get("LLM_MODEL_ALIAS", "standard"),
)
response = client.generate(
	CanonicalRequest(messages=[{"role": "user", "content": "Hello"}])
)
print(response.text)
```

The transport appends `/chat/completions` to the base URL. Transport failures are reported as `HttpStatusError`, `TransportTimeoutError`, `TransportNetworkError`, or `InvalidResponseError`. This POC does not retry requests.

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

The model names and capability records in `config/capabilities.json` are illustrative, not verified provider contracts. Verify each model and parameter against the provider before relying on the table. `LiteLLMCompatibilityAdapter` and `GoModelCompatibilityAdapter` currently exercise compatible payload shapes only; they do not call or configure those products directly.

`vendor_options` is an escape hatch for provider-specific fields. A field is passed only when the selected model profile explicitly lists it as supported, and reserved request fields cannot be overridden. Prefer canonical request fields where available.

## Rules

- No vendor fields in business code or prompt records.
- Capability overrides take precedence over third-party tables.
- Every dropped or remapped parameter is logged with alias and concrete model.
- Model swaps require a configuration change, not a business-code deployment.

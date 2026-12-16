# LLM API Resilience

A proof-of-concept for isolating business code from vendor wire formats and model capability changes. The implementation is intentionally small and is not production-ready.

## Architecture

Business code depends on `LLMClient.generate(CanonicalRequest)`. The in-house adapter maps canonical fields using the capability registry, then calls the transport port. The HTTP transport applies the request timeout and normalizes transport failures; offline tests use a fake transport. LiteLLM- and GoModel-shaped adapters are compatibility exercises, not configured product integrations.

Source: [`docs/architecture.mmd`](docs/architecture.mmd).

```mermaid
flowchart LR
    subgraph app["Business application boundary"]
        business["Business code"]
        request["CanonicalRequest"]
        port["LLMClient port"]
        business --> request
        request --> port
    end
    subgraph local["Repository boundary"]
        adapter["InHouseChatAdapter"]
        registry["CapabilityRegistry"]
        config["config/capabilities.json"]
        transport["Transport port"]
        http["HttpTransport"]
        fake["FakeTransport"]
        tests["Translator and transport tests"]
        response["CanonicalResponse"]
        port --> adapter
        config --> registry
        registry --> adapter
        adapter --> transport
        adapter --> response
        transport --> http
        transport --> fake
        tests --> fake
        tests --> adapter
    end
    subgraph provider["External provider trust boundary"]
        endpoint["OpenAI-compatible API endpoint"]
    end
    http --> endpoint
    endpoint --> http
```

## Limitations and Non-Goals

- This is a proof-of-concept, not a production-ready client or reliability layer.
- Requests are not retried. There is no circuit breaker, rate limiter, connection pool, or fallback provider.
- The HTTP transport uses a fixed 30-second timeout and targets an OpenAI-compatible chat-completions path; provider-specific behavior is not verified by live tests.
- Capability profiles are illustrative configuration, not verified provider contracts. The LiteLLM- and GoModel-shaped adapters do not call or configure those products.
- The package does not provide secret management, key rotation, distributed tracing, or guarantees about provider data retention.

## Security

See [SECURITY.md](SECURITY.md) for private vulnerability reporting and [the threat model](docs/threat-model.md) for the controls evidenced by tests and the gaps that remain.

## Engineering evidence

- [Offline adapter contract evaluation](docs/evaluations.md) measures request translation only; it is not an evaluation of model answer quality.
- [Observability](docs/observability.md) documents the failure classes and current logging boundary.
- [Reliability](docs/reliability.md) records implemented behavior and gaps.
- Install the locked test environment with `make setup`; run `make test`, `make lint`, or `make eval`. Requires GNU Make and uv.
- Read [CONTRIBUTING.md](CONTRIBUTING.md), [Engineering Principles](docs/engineering-principles.md), [ROADMAP.md](ROADMAP.md), and [CHANGELOG.md](CHANGELOG.md) before proposing changes.

## Run tests

```powershell
make setup
make test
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

## Lessons Learned / Trade-offs

- A canonical request boundary reduces vendor coupling, but it does not make
  provider behavior interchangeable or remove the need to verify capabilities.
- Explicit capability allowlists make unsupported parameters visible and
  prevent silent pass-through, at the cost of maintaining model-specific data.
- Fake-transport tests are deterministic and useful for adapter contracts;
  they do not establish live provider compatibility, model quality, latency, or
  cost. Those remain unmeasured here.
- Retries, circuit breaking, rate limiting, fallback, and redaction remain
  gaps; describing the gaps is not evidence that the controls exist.

## Related Projects

- [hard-problems-polya](https://github.com/Hrithikesh-Computer/hard-problems-polya) demonstrates a structured reasoning and verification practice that is independent of this API adapter.
- [median-two-sorted-arrays-polya](https://github.com/Hrithikesh-Computer/median-two-sorted-arrays-polya) explores how explicit input contracts shape algorithm selection and testing.
- [production-agentic-ai](https://github.com/Hrithikesh-Computer/production-agentic-ai/tree/article-crm-local-evidence) studies broader agent reliability questions; this proof of concept is not integrated into that repository.

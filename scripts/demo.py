from __future__ import annotations

import os

from llm_resilience.fake_transport import FakeTransport
from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import HttpTransport
from llm_resilience.types import CanonicalRequest


def main() -> int:
    """Run an offline mock demo or an explicitly enabled live-provider demo."""
    root = os.path.dirname(os.path.dirname(__file__))
    registry = CapabilityRegistry(os.path.join(root, "config", "capabilities.json"))

    if os.environ.get("LLM_LIVE_TESTS") == "1":
        provider_url = os.environ.get("LLM_PROVIDER_URL")
        api_key = os.environ.get("LLM_API_KEY")
        if not provider_url or not api_key:
            raise RuntimeError("LLM_LIVE_TESTS=1 requires LLM_PROVIDER_URL and LLM_API_KEY")
        transport = HttpTransport(provider_url, api_key)
        mode = "live provider"
    else:
        transport = FakeTransport()
        mode = "offline mock"

    alias = os.environ.get("LLM_MODEL_ALIAS", "standard")
    client = InHouseChatAdapter(transport, registry, alias)
    response = client.generate(
        CanonicalRequest(
            messages=[{"role": "user", "content": "Reply briefly: demo OK"}],
            trace_id="llm-api-resilience-demo",
        )
    )
    print(f"mode={mode}")
    print(f"text={response.text}")
    print(f"elapsed_ms={response.elapsed_ms}")
    print(f"usage={response.usage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

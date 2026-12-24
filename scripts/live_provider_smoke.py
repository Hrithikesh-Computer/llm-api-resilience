from __future__ import annotations

import os
import sys
from pathlib import Path

from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.transport import HttpTransport
from llm_resilience.types import CanonicalRequest


def main() -> int:
    """Make one explicitly opted-in, low-token live request without logging content."""
    if os.environ.get("LLM_LIVE_TESTS") != "1":
        print("Refusing live call: set LLM_LIVE_TESTS=1 explicitly.", file=sys.stderr)
        return 2

    provider_url = os.environ.get("LLM_PROVIDER_URL", "").strip()
    api_key = os.environ.get("LLM_API_KEY", "")
    if not provider_url or not api_key:
        print(
            "Missing LLM_PROVIDER_URL or LLM_API_KEY. Configure them as "
            "environment secrets; do not commit credentials.",
            file=sys.stderr,
        )
        return 2

    root = Path(__file__).resolve().parents[1]
    registry = CapabilityRegistry(str(root / "config" / "capabilities.json"))
    alias = os.environ.get("LLM_MODEL_ALIAS", "").strip() or "standard"
    client = InHouseChatAdapter(
        HttpTransport(provider_url, api_key, timeout=30),
        registry,
        alias,
    )

    try:
        response = client.generate(
            CanonicalRequest(
                messages=[
                    {
                        "role": "user",
                        "content": "Reply with exactly the two letters: OK",
                    }
                ],
                max_output_tokens=8,
                trace_id="manual-live-provider-smoke",
            )
        )
    except Exception as error:
        # Transport exceptions are normalized and omit response bodies/credentials.
        print(
            f"Live provider smoke test failed: {type(error).__name__}: {error}",
            file=sys.stderr,
        )
        return 1

    if not response.text.strip():
        print("Live provider returned an empty text response.", file=sys.stderr)
        return 1

    print("Live provider smoke test: PASS")
    print(f"model_alias={alias}")
    print(f"elapsed_ms={response.elapsed_ms}")
    print(f"usage={response.usage}")
    print("response_content=not_logged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import json

from llm_resilience.fake_transport import FakeTransport
from llm_resilience.inhouse_adapter import InHouseChatAdapter
from llm_resilience.litellm_adapter import LiteLLMCompatibilityAdapter
from llm_resilience.policy import CapabilityRegistry
from llm_resilience.types import CanonicalRequest


REGISTRY = "config/capabilities.json"
SCHEMA = {"name": "answer", "strict": True, "schema": {"type": "object"}}


def base_request() -> CanonicalRequest:
    return CanonicalRequest(
        messages=[{"role": "user", "content": "Hello"}],
        max_output_tokens=300,
        creativity=0.2,
        reasoning_effort="medium",
        json_schema=SCHEMA,
    )


def test_standard_alias_builds_payload():
    registry = CapabilityRegistry(REGISTRY)
    transport = FakeTransport()
    client = InHouseChatAdapter(transport, registry, "standard")

    payload = client.translate(base_request())

    assert payload["model"] == "vendor-model-standard"
    assert payload["temperature"] == 0.2
    assert payload["max_completion_tokens"] == 300
    assert "reasoning_effort" not in payload


def test_reasoning_alias_drops_temperature():
    registry = CapabilityRegistry(REGISTRY)
    transport = FakeTransport()
    client = LiteLLMCompatibilityAdapter(transport, registry, "reasoning")

    payload = client.translate(base_request())

    assert payload["model"] == "vendor-model-reasoning"
    assert "temperature" not in payload
    assert payload["reasoning_effort"] == "medium"


def test_generate_normalizes_response():
    registry = CapabilityRegistry(REGISTRY)
    transport = FakeTransport()
    client = InHouseChatAdapter(transport, registry, "standard")

    result = client.generate(CanonicalRequest(messages=[{"role": "user", "content": "Hi"}]))

    assert result.text == "ok"
    assert result.finish_reason == "stop"
    assert result.raw["choices"]


def test_model_swap_requires_registry_change_only():
    registry = CapabilityRegistry(REGISTRY)
    transport = FakeTransport()
    standard = InHouseChatAdapter(transport, registry, "standard")
    reasoning = InHouseChatAdapter(transport, registry, "reasoning")

    assert standard.translate(base_request())["model"] == "vendor-model-standard"
    assert reasoning.translate(base_request())["model"] == "vendor-model-reasoning"


def test_litellm_adapter_respects_registry_for_all_canonical_fields(tmp_path):
    data = json.loads(open(REGISTRY, encoding="utf-8").read())
    profile = data["models"]["vendor-model-standard"]
    profile["unsupported"].extend(["max_completion_tokens", "response_format"])
    path = tmp_path / "capabilities.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    registry = CapabilityRegistry(path)
    client = LiteLLMCompatibilityAdapter(FakeTransport(), registry, "standard")

    payload = client.translate(base_request())

    assert "max_completion_tokens" not in payload
    assert "response_format" not in payload


def test_vendor_options_cannot_override_reserved_or_unsupported_fields(tmp_path, caplog):
    import logging

    data = json.loads(open(REGISTRY, encoding="utf-8").read())
    data["models"]["vendor-model-standard"]["supported"].append("vendor_extension")
    path = tmp_path / "capabilities.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    registry = CapabilityRegistry(path)
    client = InHouseChatAdapter(FakeTransport(), registry, "standard")
    request = CanonicalRequest(
        messages=[{"role": "user", "content": "Hello"}],
        creativity=0.2,
        vendor_options={
            "model": "injected-model",
            "messages": [],
            "temperature": 0.9,
            "unknown_option": True,
            "vendor_extension": True,
        },
    )

    with caplog.at_level(logging.INFO, logger="llm_resilience"):
        payload = client.translate(request)

    assert payload["model"] == "vendor-model-standard"
    assert payload["messages"] == request.messages
    assert payload["temperature"] == 0.2
    assert payload["vendor_extension"] is True
    assert "unknown_option" not in payload
    assert "model=injected-model" not in caplog.text
    assert "action=dropped" in caplog.text
    assert "alias=standard" in caplog.text
    assert "model=vendor-model-standard" in caplog.text

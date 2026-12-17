import json

import pytest

from llm_resilience.policy import CapabilityRegistry


REGISTRY = "config/capabilities.json"


def test_alias_resolution():
    registry = CapabilityRegistry(REGISTRY)
    assert registry.resolve_model("reasoning") == "vendor-model-reasoning"


def test_unknown_alias_is_explicit():
    registry = CapabilityRegistry(REGISTRY)
    with pytest.raises(ValueError, match="Unknown model alias"):
        registry.resolve_model("missing")


def test_unsupported_parameter_is_not_passed_through_canonically(tmp_path):
    data = json.loads(open(REGISTRY, encoding="utf-8").read())
    data["models"]["vendor-model-reasoning"]["unsupported"] = ["temperature"]
    data["models"]["vendor-model-reasoning"]["supported"] = ["reasoning_effort"]
    path = tmp_path / "capabilities.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    registry = CapabilityRegistry(path)
    assert not registry.supports("reasoning", "temperature")


def test_alias_to_missing_model_is_rejected_at_load_time(tmp_path):
    data = json.loads(open(REGISTRY, encoding="utf-8").read())
    data["aliases"]["standard"] = "missing-model"
    path = tmp_path / "capabilities.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match="refers to missing model profile"):
        CapabilityRegistry(path)


def test_malformed_capability_list_is_rejected_at_load_time(tmp_path):
    data = json.loads(open(REGISTRY, encoding="utf-8").read())
    data["models"]["vendor-model-standard"]["supported"] = "temperature"
    path = tmp_path / "capabilities.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match="supported as a list"):
        CapabilityRegistry(path)


def test_missing_surface_is_rejected_at_load_time(tmp_path):
    data = json.loads(open(REGISTRY, encoding="utf-8").read())
    del data["models"]["vendor-model-standard"]["surface"]
    path = tmp_path / "capabilities.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match="non-empty surface string"):
        CapabilityRegistry(path)


def test_invalid_anthropic_default_max_tokens_is_rejected(tmp_path):
    data = json.loads(open(REGISTRY, encoding="utf-8").read())
    data["models"]["anthropic-claude-standard"]["default_max_tokens"] = 0
    path = tmp_path / "capabilities.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match="[Dd]efault max_tokens"):
        CapabilityRegistry(path)

from dataclasses import FrozenInstanceError
from dataclasses import asdict
import json

import pytest

from llm_resilience.types import CanonicalRequest, CanonicalResponse


def test_request_snapshot_is_deeply_immutable():
    messages = [{"role": "user", "content": "original"}]
    json_schema = {"type": "object", "properties": {"answer": {"type": "string"}}}
    vendor_options = {"metadata": {"source": "caller"}}

    request = CanonicalRequest(
        messages=messages,
        json_schema=json_schema,
        vendor_options=vendor_options,
    )

    messages[0]["content"] = "changed externally"
    json_schema["properties"]["answer"]["type"] = "number"
    vendor_options["metadata"]["source"] = "changed externally"

    assert request.messages == [{"role": "user", "content": "original"}]
    assert request.json_schema["properties"]["answer"]["type"] == "string"
    assert request.vendor_options["metadata"]["source"] == "caller"

    with pytest.raises(TypeError):
        request.messages[0]["content"] = "changed in place"
    with pytest.raises(TypeError):
        request.messages.append({"role": "user", "content": "new"})
    with pytest.raises(TypeError):
        request.json_schema["properties"]["answer"]["type"] = "number"
    with pytest.raises(TypeError):
        request.vendor_options["metadata"]["source"] = "changed in place"
    with pytest.raises(TypeError):
        request.vendor_options.update({"new": True})

    with pytest.raises(FrozenInstanceError):
        request.trace_id = "changed"


def test_response_snapshot_is_deeply_immutable():
    raw = {"choices": [{"message": {"content": "ok"}}]}
    usage = {"prompt_tokens": 11, "completion_tokens": 3}

    response = CanonicalResponse(text="ok", raw=raw, usage=usage)

    raw["choices"][0]["message"]["content"] = "changed externally"
    usage["prompt_tokens"] = 99

    assert response.raw["choices"][0]["message"]["content"] == "ok"
    assert response.usage["prompt_tokens"] == 11

    with pytest.raises(TypeError):
        response.raw["choices"][0]["message"]["content"] = "changed in place"
    with pytest.raises(TypeError):
        response.usage["prompt_tokens"] = 99
    with pytest.raises(TypeError):
        response.raw["choices"].append({"message": {"content": "new"}})


def test_nested_containers_remain_compatible_with_list_dict_json_and_equality():
    request = CanonicalRequest(
        messages=[{"role": "user", "content": "Hello"}],
        json_schema={"type": "object", "properties": {}},
        vendor_options={"metadata": {"attempt": 1}},
    )
    response = CanonicalResponse(
        text="ok",
        raw={"choices": [{"message": {"content": "ok"}}]},
        usage={"total_tokens": 4},
    )

    assert isinstance(request.messages, list)
    assert isinstance(request.messages[0], dict)
    assert isinstance(request.json_schema, dict)
    assert isinstance(request.vendor_options["metadata"], dict)
    assert isinstance(response.raw, dict)
    assert isinstance(response.usage, dict)

    assert request.messages == [{"role": "user", "content": "Hello"}]
    assert request == CanonicalRequest(
        messages=[{"role": "user", "content": "Hello"}],
        json_schema={"type": "object", "properties": {}},
        vendor_options={"metadata": {"attempt": 1}},
    )

    request_dict = request.to_dict()
    assert request_dict["messages"] == [{"role": "user", "content": "Hello"}]
    assert CanonicalRequest.from_dict(request_dict) == request

    response_dict = response.to_dict()
    assert response_dict["raw"]["choices"][0]["message"]["content"] == "ok"
    assert CanonicalResponse.from_dict(response_dict) == response
    assert json.loads(json.dumps(request.to_dict())) == request.to_dict()
    assert json.loads(json.dumps(response.to_dict())) == response.to_dict()

    as_dict = asdict(request)
    assert as_dict["messages"] == [{"role": "user", "content": "Hello"}]
    assert isinstance(as_dict["messages"], list)


def test_value_objects_are_hashable_when_nested_data_is_frozen():
    request = CanonicalRequest(
        messages=[{"role": "user", "content": "Hello"}],
        json_schema={"type": "object", "properties": {"answer": {"type": "string"}}},
        vendor_options={"metadata": ["fixed"]},
    )
    response = CanonicalResponse(
        text="ok",
        raw={"choices": [{"message": {"content": "ok"}}]},
        usage={"prompt_tokens": 11},
    )

    assert len({request}) == 1
    assert len({response}) == 1
    assert len({request, CanonicalRequest(
        messages=[{"role": "user", "content": "Hello"}],
        json_schema={"type": "object", "properties": {"answer": {"type": "string"}}},
        vendor_options={"metadata": ["fixed"]},
    )}) == 1

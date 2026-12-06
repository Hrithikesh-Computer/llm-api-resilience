from typing import Any

from .transport import Transport


class FakeTransport(Transport):
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append({"url": url, "payload": payload})
        return {
            "choices": [{"message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
        }

from abc import ABC, abstractmethod
from typing import Any


class Transport(ABC):
    @abstractmethod
    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class HttpTransport(Transport):
    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            import urllib.request
            import json

            req = urllib.request.Request(
                f"{self.base_url}{url}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise RuntimeError(f"LLM transport failed: {exc}") from exc

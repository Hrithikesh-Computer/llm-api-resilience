from abc import ABC, abstractmethod
import json
import socket
from typing import Any
import urllib.error
import urllib.request


class TransportError(RuntimeError):
    """Base class for failures while sending or decoding a provider response."""


class HttpStatusError(TransportError):
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"LLM provider returned HTTP {status_code}")


class TransportTimeoutError(TransportError):
    pass


class TransportNetworkError(TransportError):
    pass


class InvalidResponseError(TransportError):
    pass


class Transport(ABC):
    @abstractmethod
    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class HttpTransport(Transport):
    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url}{url}",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            raise HttpStatusError(exc.code) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise TransportTimeoutError("LLM request timed out") from exc
            raise TransportNetworkError("LLM network request failed") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise TransportTimeoutError("LLM request timed out") from exc
        except OSError as exc:
            raise TransportNetworkError("LLM network request failed") from exc

        try:
            result = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InvalidResponseError("LLM provider returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise InvalidResponseError("LLM provider response must be a JSON object")
        return result

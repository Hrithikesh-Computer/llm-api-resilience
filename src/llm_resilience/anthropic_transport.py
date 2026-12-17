import json
import socket
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from .transport import (
    HttpStatusError,
    InvalidResponseError,
    MAX_RESPONSE_BYTES,
    ResponseTooLargeError,
    Transport,
    TransportNetworkError,
    TransportTimeoutError,
    _open_url,
    _serialize_payload,
    validate_timeout,
)
from .types import RequestValidationError


class AnthropicMessagesTransport(Transport):
    """HTTP transport for Anthropic Messages API-shaped provider calls."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        api_version: str = "2023-06-01",
        timeout: float = 30.0,
    ) -> None:
        if not isinstance(base_url, str):
            raise RequestValidationError("base_url must be a string")
        if not isinstance(api_key, str) or not api_key:
            raise RequestValidationError("api_key must be a non-empty string")
        if not isinstance(api_version, str) or not api_version:
            raise RequestValidationError("api_version must be a non-empty string")
        try:
            parsed_url = urlsplit(base_url)
        except ValueError as exc:
            raise RequestValidationError(
                "base_url must be a valid absolute HTTPS URL"
            ) from exc
        if (
            parsed_url.scheme.lower() != "https"
            or not parsed_url.hostname
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise RequestValidationError(
                "base_url must be an absolute HTTPS URL without credentials, "
                "query, or fragment"
            )
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.api_version = api_version
        self.timeout = validate_timeout(timeout)

    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = _serialize_payload(payload)
        request = urllib.request.Request(
            f"{self.base_url}{url}",
            data=body,
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": self.api_version,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with _open_url(request, timeout=self.timeout) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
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

        if len(body) > MAX_RESPONSE_BYTES:
            raise ResponseTooLargeError(
                "provider response exceeds the 1 MiB (1048576-byte) limit"
            )

        try:
            result = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InvalidResponseError("LLM provider returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise InvalidResponseError("LLM provider response must be a JSON object")
        return result

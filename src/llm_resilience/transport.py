from abc import ABC, abstractmethod
import json
import math
import socket
from typing import Any
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from .types import RequestValidationError


MAX_REQUEST_BYTES = 1024 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024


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


class ResponseTooLargeError(TransportError):
    pass


class RequestTooLargeError(RequestValidationError):
    pass


def validate_timeout(timeout: float) -> float:
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise RequestValidationError("timeout must be a positive finite number")
    try:
        normalized = float(timeout)
    except OverflowError as exc:
        raise RequestValidationError(
            "timeout must be a positive finite number"
        ) from exc
    if not math.isfinite(normalized) or normalized <= 0:
        raise RequestValidationError("timeout must be a positive finite number")
    return normalized


def is_retryable_error(error: TransportError) -> bool:
    """Classify transient failures; this does not imply a request is safe to replay."""
    if isinstance(error, (TransportTimeoutError, TransportNetworkError)):
        return True
    if isinstance(error, HttpStatusError):
        return (
            error.status_code == 408
            or error.status_code == 429
            or 500 <= error.status_code <= 599
        )
    return False


class _HTTPSOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        source = urlsplit(request.full_url)
        destination = urlsplit(new_url)
        try:
            same_origin = (
                source.scheme.lower() == destination.scheme.lower() == "https"
                and source.hostname == destination.hostname
                and (source.port or 443) == (destination.port or 443)
                and destination.username is None
                and destination.password is None
            )
        except ValueError:
            same_origin = False
        if not same_origin:
            raise urllib.error.HTTPError(
                request.full_url,
                code,
                "redirect outside the HTTPS origin is not allowed",
                headers,
                response,
            )
        return super().redirect_request(
            request, response, code, message, headers, new_url
        )


def _open_url(request: urllib.request.Request, timeout: float):
    opener = urllib.request.build_opener(_HTTPSOnlyRedirectHandler())
    return opener.open(request, timeout=timeout)


def _serialize_payload(payload: dict[str, Any]) -> bytes:
    if not isinstance(payload, dict):
        raise RequestValidationError("request payload must be a JSON object")
    try:
        body = json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise RequestValidationError("request payload must be valid JSON") from exc
    if len(body) > MAX_REQUEST_BYTES:
        raise RequestTooLargeError(
            "serialized request exceeds the 1 MiB (1048576-byte) limit"
        )
    return body


def validate_payload_size(payload: dict[str, Any]) -> None:
    _serialize_payload(payload)


class Transport(ABC):
    @abstractmethod
    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class HttpTransport(Transport):
    def __init__(self, base_url: str, api_key: str, timeout: float = 30.0) -> None:
        if not isinstance(base_url, str):
            raise RequestValidationError("base_url must be a string")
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
        self.timeout = validate_timeout(timeout)

    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = _serialize_payload(payload)
        request = urllib.request.Request(
            f"{self.base_url}{url}",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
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

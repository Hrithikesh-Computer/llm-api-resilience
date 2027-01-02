"""Deterministic tests for the transport retryability classification.

These tests do not perform network calls or implement retries. Retryability is
only a classification hint; replay safety and idempotency remain caller concerns.
"""
import pytest

from llm_resilience.transport import (
    HttpStatusError,
    InvalidResponseError,
    ResponseTooLargeError,
    TransportNetworkError,
    TransportTimeoutError,
    is_retryable_error,
)


@pytest.mark.parametrize(
    "error",
    [
        TransportTimeoutError("timeout"),
        TransportNetworkError("network unavailable"),
        HttpStatusError(408),
        HttpStatusError(429),
        HttpStatusError(500),
        HttpStatusError(501),
        HttpStatusError(503),
        HttpStatusError(599),
    ],
)
def test_transient_transport_failures_are_classified_retryable(error):
    assert is_retryable_error(error) is True


@pytest.mark.parametrize(
    "error",
    [
        HttpStatusError(400),
        HttpStatusError(401),
        HttpStatusError(403),
        HttpStatusError(404),
        InvalidResponseError("malformed"),
        ResponseTooLargeError("oversized"),
    ],
)
def test_permanent_or_contract_failures_are_not_retryable(error):
    assert is_retryable_error(error) is False

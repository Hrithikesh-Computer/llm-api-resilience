import pytest

from llm_resilience.circuit_breaker import (
    CircuitBreakerLLMClient,
    CircuitBreakerOpenError,
    CircuitState,
)
from llm_resilience.port import LLMClient
from llm_resilience.transport import TransportTimeoutError
from llm_resilience.types import CanonicalRequest, CanonicalResponse


REQUEST = CanonicalRequest(messages=[{"role": "user", "content": "hello"}])
RESPONSE = CanonicalResponse(text="ok")


class ManualClock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FakeClient(LLMClient):
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def generate(self, request):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_breaker_opens_after_configured_transient_failures():
    client = FakeClient([TransportTimeoutError("timeout"), TransportTimeoutError("timeout")])
    breaker = CircuitBreakerLLMClient(client, failure_threshold=2)

    for _ in range(2):
        with pytest.raises(TransportTimeoutError):
            breaker.generate(REQUEST)

    assert breaker.state is CircuitState.OPEN
    assert breaker.failure_count == 2
    with pytest.raises(CircuitBreakerOpenError):
        breaker.generate(REQUEST)
    assert client.calls == 2


def test_breaker_allows_one_successful_probe_after_recovery_timeout():
    clock = ManualClock()
    client = FakeClient([TransportTimeoutError("timeout"), RESPONSE])
    breaker = CircuitBreakerLLMClient(
        client, failure_threshold=1, recovery_timeout=5, clock=clock
    )

    with pytest.raises(TransportTimeoutError):
        breaker.generate(REQUEST)
    with pytest.raises(CircuitBreakerOpenError):
        breaker.generate(REQUEST)

    clock.advance(5)
    assert breaker.generate(REQUEST) is RESPONSE
    assert breaker.state is CircuitState.CLOSED
    assert breaker.failure_count == 0


def test_failed_recovery_probe_reopens_the_circuit():
    clock = ManualClock()
    client = FakeClient([TransportTimeoutError("initial"), TransportTimeoutError("probe")])
    breaker = CircuitBreakerLLMClient(
        client, failure_threshold=1, recovery_timeout=2, clock=clock
    )

    with pytest.raises(TransportTimeoutError):
        breaker.generate(REQUEST)
    clock.advance(2)
    with pytest.raises(TransportTimeoutError):
        breaker.generate(REQUEST)

    assert breaker.state is CircuitState.OPEN
    with pytest.raises(CircuitBreakerOpenError):
        breaker.generate(REQUEST)


def test_non_transport_exception_does_not_count_as_provider_failure():
    client = FakeClient([ValueError("caller error"), RESPONSE])
    breaker = CircuitBreakerLLMClient(client, failure_threshold=1)

    with pytest.raises(ValueError, match="caller error"):
        breaker.generate(REQUEST)

    assert breaker.state is CircuitState.CLOSED
    assert breaker.failure_count == 0
    assert breaker.generate(REQUEST) is RESPONSE


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"failure_threshold": 0}, "failure_threshold"),
        ({"failure_threshold": True}, "failure_threshold"),
        ({"recovery_timeout": 0}, "recovery_timeout"),
        ({"recovery_timeout": float("inf")}, "recovery_timeout"),
        ({"recovery_timeout": float("nan")}, "recovery_timeout"),
        ({"recovery_timeout": 10**400}, "recovery_timeout"),
        ({"recovery_timeout": True}, "recovery_timeout"),
        ({"clock": None}, "clock"),
    ],
)
def test_invalid_configuration_is_rejected(kwargs, message):
    with pytest.raises(ValueError, match=message):
        CircuitBreakerLLMClient(FakeClient([]), **kwargs)

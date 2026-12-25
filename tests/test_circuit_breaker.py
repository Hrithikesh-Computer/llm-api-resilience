import threading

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



def test_only_one_concurrent_half_open_recovery_probe_is_allowed():
    clock = ManualClock()
    probe_started = threading.Event()
    release_probe = threading.Event()

    class BlockingProbeClient(LLMClient):
        def __init__(self):
            self.calls = 0

        def generate(self, request):
            self.calls += 1
            if self.calls == 1:
                raise TransportTimeoutError("initial failure")
            probe_started.set()
            assert release_probe.wait(timeout=5), "test did not release recovery probe"
            return RESPONSE

    client = BlockingProbeClient()
    breaker = CircuitBreakerLLMClient(
        client, failure_threshold=1, recovery_timeout=2, clock=clock
    )

    with pytest.raises(TransportTimeoutError):
        breaker.generate(REQUEST)

    clock.advance(2)
    results = []
    errors = []

    def run_probe():
        try:
            results.append(breaker.generate(REQUEST))
        except BaseException as exc:
            errors.append(exc)

    probe_thread = threading.Thread(target=run_probe)
    probe_thread.start()
    try:
        assert probe_started.wait(timeout=2), "recovery probe did not start"

        with pytest.raises(CircuitBreakerOpenError, match="probe is already running"):
            breaker.generate(REQUEST)

        assert client.calls == 2
    finally:
        release_probe.set()
        probe_thread.join(timeout=2)

    assert not probe_thread.is_alive()
    assert errors == []
    assert results == [RESPONSE]
    assert client.calls == 2
    assert breaker.state is CircuitState.CLOSED


def test_late_success_cannot_close_circuit_after_concurrent_failure():
    first_request_started = threading.Event()
    release_first_request = threading.Event()
    second_request_failed = threading.Event()

    class RacingClient(LLMClient):
        def __init__(self):
            self.calls = 0
            self.lock = threading.Lock()

        def generate(self, request):
            with self.lock:
                self.calls += 1
                call_number = self.calls

            if call_number == 1:
                first_request_started.set()
                assert release_first_request.wait(timeout=5)
                return RESPONSE

            second_request_failed.set()
            raise TransportTimeoutError("concurrent provider failure")

    client = RacingClient()
    breaker = CircuitBreakerLLMClient(client, failure_threshold=1)
    first_results = []
    first_errors = []

    def run_first_request():
        try:
            first_results.append(breaker.generate(REQUEST))
        except BaseException as exc:
            first_errors.append(exc)

    first_thread = threading.Thread(target=run_first_request)
    first_thread.start()
    assert first_request_started.wait(timeout=2)

    with pytest.raises(TransportTimeoutError, match="concurrent provider failure"):
        breaker.generate(REQUEST)

    assert second_request_failed.is_set()
    assert breaker.state is CircuitState.OPEN

    release_first_request.set()
    first_thread.join(timeout=2)

    assert not first_thread.is_alive()
    assert first_errors == []
    assert first_results == [RESPONSE]
    assert breaker.state is CircuitState.OPEN
    assert client.calls == 2

    with pytest.raises(CircuitBreakerOpenError):
        breaker.generate(REQUEST)
    assert client.calls == 2

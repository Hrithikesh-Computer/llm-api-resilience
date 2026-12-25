"""Optional, fail-fast circuit breaker for synchronous LLM clients.

The breaker deliberately does not retry requests. A caller may wrap an LLMClient
when it wants to stop sending traffic to a provider that is repeatedly failing.
"""
from __future__ import annotations

import math
import threading
import time
from enum import Enum
from typing import Callable

from .port import LLMClient
from .transport import TransportError
from .types import CanonicalRequest, CanonicalResponse


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerOpenError(RuntimeError):
    """Raised when the breaker is open or another half-open probe is running."""


class CircuitBreakerLLMClient(LLMClient):
    """Wrap an LLM client with a thread-safe, single-probe circuit breaker.

    Only normalized TransportError failures count towards the threshold.
    Unexpected exceptions are propagated and never retried. After the recovery
    timeout, exactly one caller is allowed to probe the underlying client.

    State generations prevent a request that began in an older circuit state
    from overwriting a newer OPEN or HALF_OPEN decision when it completes late.
    """

    def __init__(
        self,
        client: LLMClient,
        *,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if isinstance(failure_threshold, bool) or not isinstance(failure_threshold, int) or failure_threshold < 1:
            raise ValueError("failure_threshold must be a positive integer")
        if isinstance(recovery_timeout, bool) or not isinstance(recovery_timeout, (int, float)):
            raise ValueError("recovery_timeout must be a positive finite number")
        try:
            timeout = float(recovery_timeout)
        except OverflowError as exc:
            raise ValueError("recovery_timeout must be a positive finite number") from exc
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("recovery_timeout must be a positive finite number")
        if not callable(clock):
            raise ValueError("clock must be callable")
        self._client = client
        self._failure_threshold = failure_threshold
        self._recovery_timeout = timeout
        self._clock = clock
        self._lock = threading.Lock()
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at: float | None = None
        self._probe_in_flight = False
        self._generation = 0

    @property
    def state(self) -> CircuitState:
        with self._lock:
            return self._state

    @property
    def failure_count(self) -> int:
        with self._lock:
            return self._failure_count

    def generate(self, request: CanonicalRequest) -> CanonicalResponse:
        with self._lock:
            now = self._clock()
            if self._state is CircuitState.OPEN:
                assert self._opened_at is not None
                if now - self._opened_at < self._recovery_timeout:
                    raise CircuitBreakerOpenError("LLM provider circuit is open")
                self._state = CircuitState.HALF_OPEN
                self._generation += 1

            if self._state is CircuitState.HALF_OPEN:
                if self._probe_in_flight:
                    raise CircuitBreakerOpenError("LLM provider recovery probe is already running")
                self._probe_in_flight = True

            generation = self._generation

        try:
            response = self._client.generate(request)
        except TransportError:
            with self._lock:
                if generation == self._generation:
                    self._failure_count += 1
                    if self._state is CircuitState.HALF_OPEN or self._failure_count >= self._failure_threshold:
                        self._state = CircuitState.OPEN
                        self._opened_at = self._clock()
                        self._probe_in_flight = False
                        self._generation += 1
            raise
        except Exception:
            with self._lock:
                if generation == self._generation:
                    if self._state is CircuitState.HALF_OPEN:
                        self._state = CircuitState.OPEN
                        self._opened_at = self._clock()
                        self._generation += 1
                    self._probe_in_flight = False
            raise
        else:
            with self._lock:
                if generation == self._generation:
                    self._state = CircuitState.CLOSED
                    self._failure_count = 0
                    self._opened_at = None
                    self._probe_in_flight = False
            return response

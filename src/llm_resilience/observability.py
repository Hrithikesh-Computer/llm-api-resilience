"""Optional OpenTelemetry-compatible transport instrumentation.

The wrapper accepts a tracer object instead of importing OpenTelemetry, so the
core package remains dependency-free. Install/configure the OpenTelemetry SDK
in the host application and pass its tracer here.
"""

from __future__ import annotations

import time
from typing import Any

from .transport import HttpStatusError, Transport


class InstrumentedTransport(Transport):
    """Add low-cardinality spans around a transport without recording payloads."""

    def __init__(
        self,
        transport: Transport,
        tracer: Any,
        *,
        provider: str,
        operation: str = "chat",
    ) -> None:
        if not isinstance(provider, str) or not provider.strip():
            raise ValueError("provider must be a non-empty string")
        if not isinstance(operation, str) or not operation.strip():
            raise ValueError("operation must be a non-empty string")
        if not callable(getattr(tracer, "start_as_current_span", None)):
            raise TypeError("tracer must provide start_as_current_span")
        self._transport = transport
        self._tracer = tracer
        self._provider = provider
        self._operation = operation

    def post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        # Deliberately omit URL, headers, model payload, prompts, and response text.
        with self._tracer.start_as_current_span("gen_ai.client.request") as span:
            span.set_attribute("gen_ai.system", self._provider)
            span.set_attribute("gen_ai.operation.name", self._operation)
            started = time.perf_counter()
            try:
                result = self._transport.post(url, payload)
            except Exception as error:
                span.set_attribute("error", True)
                span.set_attribute("error.type", type(error).__name__)
                if isinstance(error, HttpStatusError):
                    span.set_attribute("http.response.status_code", error.status_code)
                span.set_attribute(
                    "gen_ai.request.duration_ms",
                    round((time.perf_counter() - started) * 1000, 3),
                )
                raise
            span.set_attribute("error", False)
            span.set_attribute(
                "gen_ai.request.duration_ms",
                round((time.perf_counter() - started) * 1000, 3),
            )
            return result

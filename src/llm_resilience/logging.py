import logging
import json
import uuid
from typing import Any

logger = logging.getLogger("llm_resilience")


def structured_event(event: str, trace_id: str | None = None, **fields: Any) -> str:
    resolved_trace_id = trace_id or str(uuid.uuid4())
    logger.info(
        json.dumps(
            {"event": event, "trace_id": resolved_trace_id, **fields},
            sort_keys=True,
            default=str,
        )
    )
    return resolved_trace_id


def parameter_event(alias: str, model: str, action: str, parameter: str, details: dict[str, Any] | None = None) -> None:
    logger.info(
        "llm_parameter action=%s alias=%s model=%s parameter=%s details=%s",
        action,
        alias,
        model,
        parameter,
        details or {},
    )

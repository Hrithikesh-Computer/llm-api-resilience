import logging
from typing import Any

logger = logging.getLogger("llm_resilience")


def parameter_event(alias: str, model: str, action: str, parameter: str, details: dict[str, Any] | None = None) -> None:
    logger.info(
        "llm_parameter action=%s alias=%s model=%s parameter=%s details=%s",
        action,
        alias,
        model,
        parameter,
        details or {},
    )

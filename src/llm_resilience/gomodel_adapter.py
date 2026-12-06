from typing import Any

from .inhouse_adapter import InHouseChatAdapter
from .policy import CapabilityRegistry
from .transport import Transport


class GoModelCompatibilityAdapter(InHouseChatAdapter):
    """Placeholder adapter for a GoModel/OpenAI-compatible gateway."""

    def __init__(
        self,
        transport: Transport,
        registry: CapabilityRegistry,
        alias: str,
    ) -> None:
        super().__init__(transport, registry, alias)

    def translate(self, request: Any) -> dict[str, Any]:
        payload = super().translate(request)
        return payload

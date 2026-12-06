import json
from pathlib import Path
from typing import Any


class CapabilityRegistry:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.config = json.loads(self.path.read_text(encoding="utf-8"))

    def resolve_model(self, alias: str) -> str:
        try:
            return self.config["aliases"][alias]
        except KeyError as exc:
            raise ValueError(f"Unknown model alias: {alias}") from exc

    def model_profile(self, alias: str) -> dict[str, Any]:
        model = self.resolve_model(alias)
        try:
            return self.config["models"][model]
        except KeyError as exc:
            raise ValueError(f"Missing capability record for model: {model}") from exc

    def supports(self, alias: str, parameter: str) -> bool:
        profile = self.model_profile(alias)
        return parameter in profile["supported"] and parameter not in profile["unsupported"]

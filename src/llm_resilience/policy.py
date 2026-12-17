import json
from pathlib import Path
from typing import Any


class CapabilityRegistry:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        try:
            config = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid capability registry JSON at {self.path}: {exc.msg}"
            ) from exc
        self._validate(config)
        self.config: dict[str, Any] = config

    def _validate(self, config: Any) -> None:
        if not isinstance(config, dict):
            raise ValueError("Capability registry must be a JSON object")

        version = config.get("version")
        aliases = config.get("aliases")
        models = config.get("models")
        if not isinstance(version, str) or not version.strip():
            raise ValueError("Capability registry must define a non-empty version string")
        if not isinstance(aliases, dict) or not isinstance(models, dict):
            raise ValueError("Capability registry must define aliases and models objects")

        for alias, model in aliases.items():
            if not isinstance(alias, str) or not alias.strip():
                raise ValueError("Capability registry aliases must be non-empty strings")
            if not isinstance(model, str) or not model.strip():
                raise ValueError(f"Model for alias {alias!r} must be a non-empty string")
            if model not in models:
                raise ValueError(f"Alias {alias!r} refers to missing model profile {model!r}")

        for model, profile in models.items():
            if not isinstance(model, str) or not model.strip():
                raise ValueError("Capability registry model names must be non-empty strings")
            if not isinstance(profile, dict):
                raise ValueError(f"Capability profile for model {model!r} must be an object")
            surface = profile.get("surface")
            if not isinstance(surface, str) or not surface.strip():
                raise ValueError(
                    f"Capability profile for model {model!r} must define a non-empty surface string"
                )
            for capability_set in ("supported", "unsupported"):
                values = profile.get(capability_set)
                if not isinstance(values, list) or any(
                    not isinstance(value, str) or not value.strip() for value in values
                ):
                    raise ValueError(
                        f"Capability profile for model {model!r} must define "
                        f"{capability_set} as a list of non-empty strings"
                    )
            default_max_tokens = profile.get("default_max_tokens")
            if default_max_tokens is not None and (
                isinstance(default_max_tokens, bool)
                or not isinstance(default_max_tokens, int)
                or default_max_tokens <= 0
            ):
                raise ValueError(
                    f"Default max_tokens for model {model!r} must be a "
                    "positive integer"
                )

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

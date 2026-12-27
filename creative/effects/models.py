"""Serializable, validated non-destructive effect definitions."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping
import json


@dataclass(frozen=True)
class EffectParameter:
    name: str
    value: float | int | bool | str
    minimum: float | None = None
    maximum: float | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Effect parameter name cannot be empty")
        if isinstance(self.value, bool):
            return
        if isinstance(self.value, (int, float)):
            if self.minimum is not None and self.value < self.minimum:
                raise ValueError(f"{self.name} is below its minimum")
            if self.maximum is not None and self.value > self.maximum:
                raise ValueError(f"{self.name} is above its maximum")


@dataclass(frozen=True)
class EffectInstance:
    effect_id: str
    effect_type: str
    parameters: Mapping[str, EffectParameter] = field(default_factory=dict)
    enabled: bool = True
    version: int = 1

    def __post_init__(self) -> None:
        if not self.effect_id.strip() or not self.effect_type.strip():
            raise ValueError("Effect id and type are required")
        if self.version < 1:
            raise ValueError("Effect version must be positive")
        for key, parameter in self.parameters.items():
            if key != parameter.name:
                raise ValueError("Parameter mapping keys must match parameter names")

    def to_dict(self) -> dict[str, Any]:
        return {"effect_id": self.effect_id, "effect_type": self.effect_type,
                "enabled": self.enabled, "version": self.version,
                "parameters": {k: {"value": p.value, "minimum": p.minimum,
                                    "maximum": p.maximum} for k, p in self.parameters.items()}}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EffectInstance":
        raw = data.get("parameters", {})
        params = {str(k): EffectParameter(str(k), v["value"], v.get("minimum"), v.get("maximum"))
                  for k, v in raw.items()}
        return cls(str(data["effect_id"]), str(data["effect_type"]), params,
                   bool(data.get("enabled", True)), int(data.get("version", 1)))

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))


class EffectRegistry:
    def __init__(self) -> None:
        self._types: dict[str, dict[str, tuple[float | None, float | None]]] = {}

    def register(self, effect_type: str, parameters: Mapping[str, tuple[float | None, float | None]]) -> None:
        if not effect_type.strip() or effect_type in self._types:
            raise ValueError("Effect type must be non-empty and unique")
        self._types[effect_type] = dict(parameters)

    def validate(self, effect: EffectInstance) -> None:
        if effect.effect_type not in self._types:
            raise ValueError(f"Unsupported effect type: {effect.effect_type}")
        allowed = self._types[effect.effect_type]
        unknown = set(effect.parameters) - set(allowed)
        if unknown:
            raise ValueError(f"Unknown effect parameters: {', '.join(sorted(unknown))}")
        for name, parameter in effect.parameters.items():
            low, high = allowed[name]
            if isinstance(parameter.value, (int, float)) and not isinstance(parameter.value, bool):
                if low is not None and parameter.value < low or high is not None and parameter.value > high:
                    raise ValueError(f"Parameter out of range: {name}")

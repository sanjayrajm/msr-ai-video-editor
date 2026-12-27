"""Explicit local/cloud provider registry with license and hardware metadata."""
from __future__ import annotations
from ai.models import ModelInfo

class ModelRegistry:
    def __init__(self): self._models: dict[str, ModelInfo] = {}
    def register(self, model: ModelInfo) -> None:
        if not model.id or not model.license.strip(): raise ValueError("Model ID and license metadata are required")
        self._models[model.id] = model
    def get(self, model_id: str) -> ModelInfo: return self._models[model_id]
    def list_models(self, local_only: bool = False) -> list[ModelInfo]:
        return sorted((m for m in self._models.values() if not local_only or m.local), key=lambda m: m.name.casefold())
    def compatible(self, available_hardware: set[str]) -> list[ModelInfo]:
        return [m for m in self.list_models() if set(m.hardware).issubset(available_hardware)]

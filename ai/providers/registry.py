"""Explicit local/cloud provider registry with license and hardware metadata."""
from __future__ import annotations

from ai.models import ModelInfo


class ModelRegistry:
    """In-memory catalog with explicit, capability-checked model selection.

    The registry never downloads models or creates provider instances. Callers
    register only models they can actually make available to the application.
    """

    def __init__(self) -> None:
        self._models: dict[str, ModelInfo] = {}

    def register(self, model: ModelInfo) -> None:
        if not model.id or not model.id.strip():
            raise ValueError("Model ID is required")
        if not model.name or not model.name.strip():
            raise ValueError("Model name is required")
        if not model.license or not model.license.strip():
            raise ValueError("Model license metadata is required")
        if not model.provider or not model.provider.strip():
            raise ValueError("Provider name is required")
        if any(not item or not item.strip() for item in model.hardware):
            raise ValueError("Hardware requirements must be non-empty strings")
        self._models[model.id] = model

    def unregister(self, model_id: str) -> bool:
        """Remove a catalog entry; return False when it was not registered."""
        return self._models.pop(model_id, None) is not None

    def get(self, model_id: str) -> ModelInfo:
        try:
            return self._models[model_id]
        except KeyError as exc:
            raise KeyError(f"Unknown AI model: {model_id}") from exc

    def list_models(
        self,
        local_only: bool = False,
        provider: str | None = None,
    ) -> list[ModelInfo]:
        models = (
            model for model in self._models.values()
            if (not local_only or model.local)
            and (provider is None or model.provider.casefold() == provider.casefold())
        )
        return sorted(models, key=lambda model: (model.name.casefold(), model.id))

    def list_providers(self) -> list[str]:
        """Return unique provider labels in stable case-insensitive order."""
        return sorted(
            {model.provider for model in self._models.values()},
            key=str.casefold,
        )

    def compatible(self, available_hardware: set[str]) -> list[ModelInfo]:
        available = {item.casefold() for item in available_hardware}
        return [
            model for model in self.list_models()
            if {item.casefold() for item in model.hardware}.issubset(available)
        ]

    def select(
        self,
        model_id: str,
        *,
        available_hardware: set[str] | None = None,
        local_only: bool = False,
    ) -> ModelInfo:
        """Resolve a requested model without silently changing provider or mode."""
        model = self.get(model_id)
        if local_only and not model.local:
            raise ValueError(f"Model '{model.id}' is remote; local-only mode is enabled")
        if available_hardware is not None:
            available = {item.casefold() for item in available_hardware}
            required = {item.casefold() for item in model.hardware}
            missing = sorted(required - available)
            if missing:
                raise ValueError(
                    f"Model '{model.id}' requires unavailable hardware: {', '.join(missing)}"
                )
        return model

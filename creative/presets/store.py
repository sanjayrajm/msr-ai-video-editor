"""Versioned JSON preset storage with atomic writes."""
from __future__ import annotations
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

from creative.effects.models import EffectInstance


@dataclass(frozen=True)
class EffectPreset:
    preset_id: str
    name: str
    effects: tuple[EffectInstance, ...]
    version: int = 1

    def __post_init__(self) -> None:
        if not self.preset_id.strip() or not self.name.strip():
            raise ValueError("Preset id and name are required")
        if self.version != 1:
            raise ValueError("Unsupported preset version")

    def to_dict(self) -> dict[str, Any]:
        return {"version": self.version, "preset_id": self.preset_id, "name": self.name,
                "effects": [effect.to_dict() for effect in self.effects]}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "EffectPreset":
        if set(data) != {"version", "preset_id", "name", "effects"}:
            raise ValueError("Invalid preset document fields")
        if not isinstance(data["effects"], list):
            raise ValueError("Preset effects must be a list")
        return cls(str(data["preset_id"]), str(data["name"]),
                   tuple(EffectInstance.from_dict(item) for item in data["effects"]),
                   int(data["version"]))


class PresetStore:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)

    def _path(self, preset_id: str) -> Path:
        allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
        if not preset_id or any(ch not in allowed for ch in preset_id):
            raise ValueError("Preset id may contain only letters, digits, hyphens and underscores")
        return self.directory / f"{preset_id}.json"

    def save(self, preset: EffectPreset) -> Path:
        path = self._path(preset.preset_id)
        self.directory.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(preset.to_dict(), indent=2, sort_keys=True) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=f".{preset.preset_id}-", suffix=".tmp", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        except Exception:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise
        return path

    def load(self, preset_id: str) -> EffectPreset:
        with self._path(preset_id).open("r", encoding="utf-8") as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError("Preset document must be an object")
        return EffectPreset.from_dict(data)

    def list_ids(self) -> list[str]:
        if not self.directory.exists():
            return []
        return sorted(path.stem for path in self.directory.glob("*.json") if path.is_file())

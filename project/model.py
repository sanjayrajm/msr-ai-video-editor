"""Versioned, non-destructive project manifest."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import uuid

PROJECT_SCHEMA_VERSION = 1


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Project:
    id: str
    name: str
    created_at: str
    updated_at: str
    fps_num: int = 30
    fps_den: int = 1
    width: int = 1920
    height: int = 1080
    media: list[dict[str, Any]] = field(default_factory=list)
    timeline: dict[str, Any] = field(default_factory=dict)
    sequences: dict[str, dict[str, Any]] = field(default_factory=dict)
    creative_settings: dict[str, Any] = field(default_factory=dict)
    schema_version: int = PROJECT_SCHEMA_VERSION

    @classmethod
    def create(cls, name: str, fps_num: int = 30, fps_den: int = 1,
               width: int = 1920, height: int = 1080) -> "Project":
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Project name cannot be empty")
        now = utc_now()
        return cls(str(uuid.uuid4()), clean_name, now, now, fps_num, fps_den, width, height)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def save(self, path: Path) -> None:
        self.updated_at = utc_now()
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        temporary.replace(path)

    @classmethod
    def load(cls, path: Path) -> "Project":
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            version = int(raw.get("schema_version", 0))
            if version != PROJECT_SCHEMA_VERSION:
                raise ValueError(
                    f"Unsupported project schema version {version}; "
                    f"this application supports version {PROJECT_SCHEMA_VERSION}."
                )
            raw.setdefault("sequences", {})
            if not isinstance(raw["sequences"], dict):
                raise ValueError("Project manifest contains invalid sequence registry.")
            if "creative_settings" not in raw:
                raw["creative_settings"] = {}
            if not isinstance(raw["creative_settings"], dict):
                raise ValueError("Project manifest contains invalid Creative Studio settings.")
            project = cls(**raw)
            if not project.name.strip() or project.fps_num <= 0 or project.fps_den <= 0:
                raise ValueError("Project manifest contains invalid name or frame rate.")
            if project.width <= 0 or project.height <= 0:
                raise ValueError("Project manifest contains invalid dimensions.")
            return project
        except (OSError, json.JSONDecodeError, TypeError, KeyError) as exc:
            raise ValueError(f"Cannot read project file '{path}': {exc}") from exc

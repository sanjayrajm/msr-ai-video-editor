"""Validated template manifest models."""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping

_TEMPLATE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")


@dataclass(frozen=True)
class TemplateManifest:
    template_id: str
    name: str
    category: str
    description: str
    width: int
    height: int
    fps_num: int
    fps_den: int
    asset_ids: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    version: int = 1

    def __post_init__(self) -> None:
        if not _TEMPLATE_ID.fullmatch(self.template_id):
            raise ValueError("Invalid template id")
        if not self.name.strip() or not self.category.strip():
            raise ValueError("Template name and category are required")
        if not 16 <= self.width <= 16384 or not 16 <= self.height <= 16384:
            raise ValueError("Template dimensions are outside supported bounds")
        if not 1 <= self.fps_num <= 240000 or not 1 <= self.fps_den <= 10000:
            raise ValueError("Invalid template frame rate")
        if self.fps_num / self.fps_den > 240:
            raise ValueError("Template frame rate cannot exceed 240 fps")
        if len(set(self.asset_ids)) != len(self.asset_ids):
            raise ValueError("Template asset ids must be unique")
        if any(not _TEMPLATE_ID.fullmatch(item) for item in self.asset_ids):
            raise ValueError("Invalid referenced asset id")
        if any(not tag.strip() for tag in self.tags):
            raise ValueError("Template tags cannot be empty")
        if self.version != 1:
            raise ValueError("Unsupported template version")

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version, "template_id": self.template_id, "name": self.name,
            "category": self.category, "description": self.description,
            "sequence": {"width": self.width, "height": self.height,
                         "fps_num": self.fps_num, "fps_den": self.fps_den},
            "asset_ids": list(self.asset_ids), "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TemplateManifest":
        if set(data) != {"version", "template_id", "name", "category", "description", "sequence", "asset_ids", "tags"}:
            raise ValueError("Invalid template manifest fields")
        sequence = data["sequence"]
        if not isinstance(sequence, dict) or set(sequence) != {"width", "height", "fps_num", "fps_den"}:
            raise ValueError("Invalid template sequence profile")
        if not isinstance(data["asset_ids"], list) or not isinstance(data["tags"], list):
            raise ValueError("Template asset_ids and tags must be lists")
        return cls(
            template_id=str(data["template_id"]), name=str(data["name"]),
            category=str(data["category"]), description=str(data["description"]),
            width=int(sequence["width"]), height=int(sequence["height"]),
            fps_num=int(sequence["fps_num"]), fps_den=int(sequence["fps_den"]),
            asset_ids=tuple(str(x) for x in data["asset_ids"]),
            tags=tuple(str(x) for x in data["tags"]), version=int(data["version"]),
        )

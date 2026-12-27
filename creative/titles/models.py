"""Serializable title and lower-third overlay models."""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TitleTemplate:
    template_id: str
    name: str
    font_family: str = "Sans Serif"
    font_size: int = 64
    font_weight: int = 600
    color: str = "#FFFFFF"
    background_color: str = "#00000000"
    alignment: str = "center"

    def __post_init__(self) -> None:
        if not self.template_id.strip() or not self.name.strip(): raise ValueError("Template id and name are required")
        if not 8 <= self.font_size <= 500: raise ValueError("Font size must be between 8 and 500")
        if not 100 <= self.font_weight <= 900: raise ValueError("Font weight must be between 100 and 900")
        if self.alignment not in {"left", "center", "right"}: raise ValueError("Unsupported alignment")
        for color in (self.color, self.background_color):
            if len(color) not in (7, 9) or not color.startswith("#"): raise ValueError("Colors must be #RRGGBB or #RRGGBBAA")
            try: int(color[1:], 16)
            except ValueError as exc: raise ValueError("Invalid color value") from exc


@dataclass(frozen=True)
class TitleOverlay:
    text: str
    start_frame: int
    end_frame: int
    x: float = 0.5
    y: float = 0.8
    template: TitleTemplate | None = None

    def __post_init__(self) -> None:
        if not self.text.strip() or self.start_frame < 0 or self.end_frame <= self.start_frame: raise ValueError("Invalid title overlay content or frame range")
        if not 0 <= self.x <= 1 or not 0 <= self.y <= 1: raise ValueError("Title position must be normalized to 0..1")

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "start_frame": self.start_frame, "end_frame": self.end_frame,
                "x": self.x, "y": self.y, "template": None if self.template is None else self.template.__dict__}

"""Resolution-aware thumbnail composition data model."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ThumbnailText:
    text: str
    x: float
    y: float
    font_size: int = 72
    color: str = "#FFFFFF"
    stroke_color: str = "#000000"
    stroke_width: int = 4

    def __post_init__(self) -> None:
        if not self.text.strip() or not 0 <= self.x <= 1 or not 0 <= self.y <= 1: raise ValueError("Invalid thumbnail text")
        if not 8 <= self.font_size <= 500 or not 0 <= self.stroke_width <= 20: raise ValueError("Invalid thumbnail typography")


@dataclass(frozen=True)
class ThumbnailLayout:
    width: int = 1280
    height: int = 720
    background_asset_id: str | None = None
    text_layers: tuple[ThumbnailText, ...] = ()

    def __post_init__(self) -> None:
        if self.width < 320 or self.height < 180: raise ValueError("Thumbnail dimensions are too small")
        if self.width > 7680 or self.height > 4320: raise ValueError("Thumbnail dimensions exceed supported limits")
        if len(self.text_layers) > 30: raise ValueError("Too many thumbnail text layers")

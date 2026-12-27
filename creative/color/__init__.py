"""Color correction models and FFmpeg filter generation."""
from .correction import ColorCorrection, build_color_filter

__all__ = ["ColorCorrection", "build_color_filter"]

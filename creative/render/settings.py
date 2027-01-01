"""Shared, validated video look compilation for preview/export adapters."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from creative.color import ColorCorrection, build_color_filter
from creative.render.effects_transitions import build_effect_filter
from creative.render.ffmpeg import CreativeRenderError, _escape_filter_path
from creative.effects.models import EffectInstance


def build_video_filter_chain(
    effects: Iterable[EffectInstance] = (),
    color_correction: ColorCorrection | None = None,
    lut_path: str | Path | None = None,
) -> str:
    """Compile the ordered creative look shared by single- and multi-layer export.

    Order is intentional: effect stack, color correction, then 3D LUT. UI preview
    adapters can consume the same canonical chain instead of reimplementing rules.
    """
    effect_items = list(effects)
    filters: list[str] = []
    effect_chain = build_effect_filter(effect_items)
    if effect_chain:
        filters.append(effect_chain)
    if color_correction is not None:
        if not isinstance(color_correction, ColorCorrection):
            raise CreativeRenderError("color_correction must be a ColorCorrection instance")
        filters.append(build_color_filter(color_correction))
    if lut_path is not None:
        lut_file = Path(lut_path).expanduser().resolve()
        if not lut_file.is_file():
            raise CreativeRenderError(f"LUT file does not exist: {lut_file}")
        filters.append("lut3d=file=" + _escape_filter_path(lut_file))
    return ",".join(filters)

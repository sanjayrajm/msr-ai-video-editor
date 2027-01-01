from pathlib import Path

import pytest

from creative.color import ColorCorrection
from creative.effects.models import EffectInstance
from creative.render.ffmpeg import CreativeRenderError
from creative.render.settings import build_video_filter_chain


def test_shared_video_look_chain_has_stable_effect_color_lut_order(tmp_path: Path) -> None:
    lut = tmp_path / "identity.cube"
    lut.write_text(
        "LUT_3D_SIZE 2\n"
        "0 0 0\n1 0 0\n0 1 0\n1 1 0\n"
        "0 0 1\n1 0 1\n0 1 1\n1 1 1\n",
        encoding="utf-8",
    )
    effect = EffectInstance("fx", "grayscale", {})
    chain = build_video_filter_chain(
        [effect], ColorCorrection(exposure=0.5), lut
    )
    assert chain.startswith("hue=s=0,eq=brightness=")
    assert ",lut3d=file=" in chain
    assert chain.index("hue=s=0") < chain.index("eq=brightness=") < chain.index("lut3d=file=")


def test_shared_video_look_chain_accepts_effect_only() -> None:
    assert build_video_filter_chain([EffectInstance("fx", "grayscale", {})]) == "hue=s=0"


def test_shared_video_look_chain_rejects_missing_lut(tmp_path: Path) -> None:
    with pytest.raises(CreativeRenderError, match="LUT file does not exist"):
        build_video_filter_chain(lut_path=tmp_path / "missing.cube")


def test_shared_video_look_chain_rejects_invalid_color_settings_type() -> None:
    with pytest.raises(CreativeRenderError, match="ColorCorrection"):
        build_video_filter_chain(color_correction=object())  # type: ignore[arg-type]

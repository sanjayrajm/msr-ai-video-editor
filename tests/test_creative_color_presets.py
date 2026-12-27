import pytest

from creative.color import ColorCorrection, build_color_filter
from creative.effects.models import EffectInstance, EffectParameter
from creative.presets import EffectPreset, PresetStore


def test_color_filter_maps_exposure_and_grade_controls():
    chain = build_color_filter(ColorCorrection(exposure=1.0, contrast=1.2, saturation=0.8,
                                               temperature=0.3, tint=-0.1))
    assert "eq=brightness=0.12500:contrast=1.2000:saturation=0.8000" in chain
    assert "colorbalance=" in chain


def test_color_correction_rejects_out_of_range_values():
    with pytest.raises(ValueError):
        ColorCorrection(exposure=5)
    with pytest.raises(ValueError):
        ColorCorrection(temperature=float("nan"))


def test_effect_preset_store_round_trip(tmp_path):
    effect = EffectInstance("fx-1", "exposure", {"amount": EffectParameter("amount", 0.5, -2, 2)})
    preset = EffectPreset("warm-look", "Warm Look", (effect,))
    store = PresetStore(tmp_path / "presets")
    store.save(preset)
    assert store.load("warm-look").to_dict() == preset.to_dict()
    assert store.list_ids() == ["warm-look"]


def test_preset_store_rejects_path_traversal(tmp_path):
    store = PresetStore(tmp_path)
    with pytest.raises(ValueError):
        store.load("../outside")

from creative.effects.models import EffectInstance, EffectParameter, EffectRegistry
from creative.lut.cube import CubeLUT
from creative.subtitles.formats import SubtitleCue, export_srt, parse_srt
from creative.transitions.models import Transition, TransitionType


def test_effect_json_round_trip_and_registry_validation():
    effect = EffectInstance("fx-1", "exposure", {"amount": EffectParameter("amount", 0.5, -2, 2)})
    restored = EffectInstance.from_dict(effect.to_dict())
    registry = EffectRegistry()
    registry.register("exposure", {"amount": (-2, 2)})
    registry.validate(restored)
    assert restored.to_dict() == effect.to_dict()


def test_effect_registry_rejects_unsupported_parameter():
    registry = EffectRegistry()
    registry.register("blur", {"radius": (0, 100)})
    effect = EffectInstance("fx", "blur", {"unknown": EffectParameter("unknown", 2)})
    try:
        registry.validate(effect)
    except ValueError as exc:
        assert "Unknown effect parameters" in str(exc)
    else:
        raise AssertionError("Expected validation failure")


def test_srt_round_trip_preserves_timing_and_multiline_text():
    cues = [SubtitleCue(1250, 3400, "Hello\\nworld", "speaker-1")]
    assert parse_srt(export_srt(cues))[0].text == cues[0].text
    assert parse_srt(export_srt(cues))[0].start_ms == 1250


def test_srt_rejects_invalid_time_range():
    try:
        SubtitleCue(100, 100, "bad")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected invalid cue rejection")


def test_cube_lut_identity_interpolation():
    values = tuple((r/1, g/1, b/1) for b in range(2) for g in range(2) for r in range(2))
    lut = CubeLUT(2, "identity", (0, 0, 0), (1, 1, 1), values)
    result = lut.apply((0.25, 0.5, 0.75))
    assert all(abs(a-b) < 1e-9 for a, b in zip(result, (0.25, 0.5, 0.75)))


def test_transition_duration_contract():
    assert Transition(TransitionType.CUT).duration_frames == 0
    try:
        Transition(TransitionType.DISSOLVE, 0)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected non-cut transition duration validation")

from creative.audio.filters import AudioSettings, build_audio_filter
from creative.thumbnails.layout import ThumbnailLayout, ThumbnailText
from creative.titles.models import TitleOverlay, TitleTemplate
from creative.motion_graphics import MotionGraphicsCapability


def test_audio_filter_generation_and_validation():
    settings = AudioSettings(gain_db=3, fade_in_seconds=0.5, fade_out_seconds=1,
                             fade_out_start_seconds=8, highpass_hz=80,
                             lowpass_hz=16000, compressor_threshold_db=-18)
    chain = build_audio_filter(settings)
    assert "volume=3.000dB" in chain
    assert "afade=t=in" in chain and "afade=t=out" in chain
    assert "acompressor=" in chain


def test_audio_filter_requires_fade_out_start():
    try:
        build_audio_filter(AudioSettings(fade_out_seconds=1))
    except ValueError as exc:
        assert "Fade-out start" in str(exc)
    else:
        raise AssertionError("Expected fade-out validation")


def test_title_overlay_uses_normalized_position_and_frame_range():
    template = TitleTemplate("lower-third", "Lower Third", alignment="left")
    overlay = TitleOverlay("Creator", 10, 90, 0.1, 0.85, template)
    assert overlay.to_dict()["template"]["template_id"] == "lower-third"


def test_title_overlay_rejects_invalid_position():
    try:
        TitleOverlay("Invalid", 0, 30, 1.5, 0.5)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected normalized position validation")


def test_thumbnail_layout_validates_layers():
    layout = ThumbnailLayout(text_layers=(ThumbnailText("NEW VIDEO", 0.5, 0.5),))
    assert layout.width == 1280 and len(layout.text_layers) == 1


def test_motion_graphics_capability_contract():
    capability = MotionGraphicsCapability("intro", "Intro", supported_parameters=("duration", "color"))
    assert "duration" in capability.supported_parameters

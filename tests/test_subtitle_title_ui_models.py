import pytest

from creative.subtitles.formats import SubtitleCue, export_ass, parse_ass
from creative.titles.models import TitleOverlay, TitleTemplate


def test_ass_round_trip_preserves_timing_and_plain_text():
    cues = [SubtitleCue(1250, 3400, "Hello, world\nSecond line", "Speaker")]
    restored = parse_ass(export_ass(cues))
    assert restored[0].start_ms == 1250
    assert restored[0].end_ms == 3400
    assert restored[0].text == cues[0].text


def test_ass_parser_strips_inline_style_tags():
    content = """[Script Info]
ScriptType: v4.00+

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:01.20,0:00:02.50,Default,Speaker,0,0,0,,{\\i1}Hello\\Nworld{\\i0}
"""
    cue = parse_ass(content)[0]
    assert cue.text == "Helloworld".replace("Hello", "Hello\n")


def test_title_overlay_rejects_invalid_frame_range():
    with pytest.raises(ValueError):
        TitleOverlay("Title", 20, 20, template=TitleTemplate("basic", "Basic"))

import pytest

from creative.subtitles.formats import SubtitleCue, SubtitleStyle, export_ass, parse_ass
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



def test_ass_round_trip_preserves_individual_cue_styles():
    first_style = SubtitleStyle("Arial", 42, "&H0000FF00", True, False, 8, 3, 1)
    second_style = SubtitleStyle("DejaVu Sans", 30, "&H00FF0000", False, True, 2, 1, 0)
    cues = [
        SubtitleCue(0, 1200, "Green bold", style=first_style),
        SubtitleCue(1300, 2500, "Blue italic", style=second_style),
    ]

    restored = parse_ass(export_ass(cues))

    assert restored[0].style == first_style
    assert restored[1].style == second_style
    assert [cue.text for cue in restored] == ["Green bold", "Blue italic"]


def test_ass_parser_resolves_named_style_for_each_dialogue():
    content = """[Script Info]
ScriptType: v4.00+

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,DejaVu Sans,36,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,1,1,2,1,7,30,30,30,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:01.00,0:00:02.00,Caption,Speaker,0,0,0,,Styled text
"""
    cue = parse_ass(content)[0]
    assert cue.style == SubtitleStyle("DejaVu Sans", 36, "&H0000FFFF", True, True, 7, 2, 1)

"""SRT subtitle parsing and deterministic export."""
from __future__ import annotations
from dataclasses import dataclass
import re

_TIMESTAMP = re.compile(r"^(\d{2}):(\d{2}):(\d{2})[,\.](\d{3})$")


@dataclass(frozen=True, order=True)
class SubtitleCue:
    start_ms: int
    end_ms: int
    text: str
    identifier: str | None = None

    def __post_init__(self) -> None:
        if self.start_ms < 0 or self.end_ms <= self.start_ms:
            raise ValueError("Subtitle cue requires a valid positive time range")
        if not self.text.strip(): raise ValueError("Subtitle text cannot be empty")


def _ms(value: str) -> int:
    match = _TIMESTAMP.match(value.strip())
    if not match: raise ValueError(f"Invalid subtitle timestamp: {value}")
    h, m, s, ms = map(int, match.groups())
    if m >= 60 or s >= 60: raise ValueError(f"Invalid subtitle timestamp: {value}")
    return ((h*60+m)*60+s)*1000+ms


def _stamp(value: int) -> str:
    h, rem = divmod(value, 3_600_000); m, rem = divmod(rem, 60_000); s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def parse_srt(content: str) -> list[SubtitleCue]:
    cues = []
    for block in re.split(r"\n\s*\n", content.replace("\r\n", "\n").replace("\r", "\n").strip()):
        lines = block.splitlines()
        if not lines: continue
        if "-->" in lines[0]: timing = lines[0]; ident = None; body = lines[1:]
        elif len(lines) >= 2 and "-->" in lines[1]: ident = lines[0].strip(); timing = lines[1]; body = lines[2:]
        else: raise ValueError(f"Invalid SRT cue block: {block[:80]}")
        left, right = [x.strip().split()[0] for x in timing.split("-->", 1)]
        cues.append(SubtitleCue(_ms(left), _ms(right), "\n".join(body), ident))
    return sorted(cues, key=lambda cue: (cue.start_ms, cue.end_ms))


def export_srt(cues: list[SubtitleCue]) -> str:
    ordered = sorted(cues, key=lambda cue: (cue.start_ms, cue.end_ms))
    return "\n\n".join(f"{i}\n{_stamp(c.start_ms)} --> {_stamp(c.end_ms)}\n{c.text}" for i, c in enumerate(ordered, 1)) + ("\n" if ordered else "")


_ASS_TIME = re.compile(r"^(\\d+):(\\d{2}):(\\d{2})[.](\\d{2})$")
_ASS_TAGS = re.compile(r"\\{[^}]*\\}")


def _ass_ms(value: str) -> int:
    match = _ASS_TIME.match(value.strip())
    if not match:
        raise ValueError(f"Invalid ASS timestamp: {value}")
    h, m, s, centiseconds = map(int, match.groups())
    if m >= 60 or s >= 60:
        raise ValueError(f"Invalid ASS timestamp: {value}")
    return ((h * 60 + m) * 60 + s) * 1000 + centiseconds * 10


def _ass_stamp(value: int) -> str:
    total_cs = round(value / 10)
    h, rem = divmod(total_cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def parse_ass(content: str) -> list[SubtitleCue]:
    """Parse ASS Dialogue events into subtitle cues; inline styling is normalized to plain text."""
    in_events = False
    format_fields: list[str] = []
    cues: list[SubtitleCue] = []
    for line_no, raw in enumerate(content.replace("\\r\\n", "\\n").replace("\\r", "\\n").splitlines(), 1):
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            in_events = line.lower() == "[events]"
            continue
        if not in_events or not line:
            continue
        if line.lower().startswith("format:"):
            format_fields = [field.strip().lower() for field in line.split(":", 1)[1].split(",")]
            continue
        if not line.lower().startswith("dialogue:"):
            continue
        if not format_fields:
            format_fields = ["layer", "start", "end", "style", "name", "marginl", "marginr", "marginv", "effect", "text"]
        values = line.split(":", 1)[1].lstrip().split(",", len(format_fields) - 1)
        if len(values) != len(format_fields):
            raise ValueError(f"Invalid ASS Dialogue event at line {line_no}")
        fields = dict(zip(format_fields, values))
        if "start" not in fields or "end" not in fields or "text" not in fields:
            raise ValueError("ASS Events Format must include Start, End and Text")
        text = _ASS_TAGS.sub("", fields["text"]).replace(r"\\N", "\\n").replace(r"\\n", "\\n").replace(r"\\h", " ")
        cues.append(SubtitleCue(_ass_ms(fields["start"]), _ass_ms(fields["end"]), text, fields.get("name") or None))
    if not cues and "[Events]" not in content:
        raise ValueError("ASS file is missing an Events section")
    return sorted(cues, key=lambda cue: (cue.start_ms, cue.end_ms))


def export_ass(cues: list[SubtitleCue]) -> str:
    """Export plain-text cues using a readable default ASS style."""
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,1,2,1,2,40,40,40,1", "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for cue in sorted(cues, key=lambda item: (item.start_ms, item.end_ms)):
        text = cue.text.replace("\\r\\n", "\\n").replace("\\r", "\\n").replace("\\n", r"\\N").replace(",", r"\\,")
        name = (cue.identifier or "Default").replace(",", "")
        lines.append(f"Dialogue: 0,{_ass_stamp(cue.start_ms)},{_ass_stamp(cue.end_ms)},Default,{name},0,0,0,,{text}")
    return "\\n".join(lines) + "\\n"

"""SRT subtitle parsing and deterministic export."""
from __future__ import annotations
from dataclasses import dataclass
import re

_TIMESTAMP = re.compile(r"^(\d{2}):(\d{2}):(\d{2})[,\.](\d{3})$")


@dataclass(frozen=True)
class SubtitleStyle:
    font_name: str = "Arial"
    font_size: float = 48
    primary_color: str = "&H00FFFFFF"
    bold: bool = False
    italic: bool = False
    alignment: int = 2
    outline: float = 2
    shadow: float = 1

    def __post_init__(self) -> None:
        if not self.font_name.strip() or not 1 <= self.font_size <= 500:
            raise ValueError("Subtitle font name and size are invalid")
        if not re.fullmatch(r"&H[0-9A-Fa-f]{8}", self.primary_color):
            raise ValueError("ASS color must use &HAABBGGRR format")
        if self.alignment not in range(1, 10):
            raise ValueError("ASS alignment must be between 1 and 9")
        if not 0 <= self.outline <= 20 or not 0 <= self.shadow <= 20:
            raise ValueError("Subtitle outline and shadow must be between 0 and 20")


@dataclass(frozen=True, order=True)
class SubtitleCue:
    start_ms: int
    end_ms: int
    text: str
    identifier: str | None = None
    style: SubtitleStyle | None = None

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


_ASS_TIME = re.compile(r"^(\d+):(\d{2}):(\d{2})[.](\d{2})$")
_ASS_TAGS = re.compile(r"\{[^}]*\}")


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
    """Parse ASS dialogue and resolve each cue's named style definition."""
    section = ""
    style_format: list[str] = []
    event_format: list[str] = []
    styles: dict[str, SubtitleStyle] = {}
    cues: list[SubtitleCue] = []
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    default_style = SubtitleStyle()
    for line_no, raw in enumerate(normalized.splitlines(), 1):
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].lower()
            continue
        if not line:
            continue
        lower = line.lower()
        if section in {"v4+ styles", "v4 styles"}:
            if lower.startswith("format:"):
                style_format = [x.strip().lower() for x in line.split(":", 1)[1].split(",")]
            elif lower.startswith("style:"):
                values = line.split(":", 1)[1].strip().split(",")
                if not style_format:
                    continue
                if len(values) != len(style_format):
                    raise ValueError(f"Invalid ASS Style at line {line_no}")
                fields = dict(zip(style_format, [x.strip() for x in values]))
                try:
                    styles[fields["name"]] = SubtitleStyle(
                        font_name=fields.get("fontname", "Arial"),
                        font_size=float(fields.get("fontsize", 48)),
                        primary_color=fields.get("primarycolour", "&H00FFFFFF"),
                        bold=int(fields.get("bold", "0")) != 0,
                        italic=int(fields.get("italic", "0")) != 0,
                        alignment=int(fields.get("alignment", "2")),
                        outline=float(fields.get("outline", 2)),
                        shadow=float(fields.get("shadow", 1)),
                    )
                except (ValueError, KeyError) as exc:
                    raise ValueError(f"Invalid ASS Style at line {line_no}: {exc}") from exc
        elif section == "events":
            if lower.startswith("format:"):
                event_format = [x.strip().lower() for x in line.split(":", 1)[1].split(",")]
            elif lower.startswith("dialogue:"):
                if not event_format:
                    event_format = ["layer", "start", "end", "style", "name", "marginl", "marginr", "marginv", "effect", "text"]
                values = line.split(":", 1)[1].lstrip().split(",", len(event_format) - 1)
                if len(values) != len(event_format):
                    raise ValueError(f"Invalid ASS Dialogue event at line {line_no}")
                fields = dict(zip(event_format, values))
                if not {"start", "end", "text"}.issubset(fields):
                    raise ValueError("ASS Events Format must include Start, End and Text")
                raw_text = fields["text"]
                inline = _ASS_TAGS.findall(raw_text)
                text = _ASS_TAGS.sub("", raw_text).replace(r"\N", "\n").replace(r"\n", "\n").replace(r"\h", " ").replace(r"\,", ",")
                style_name = fields.get("style", "Default").strip()
                style = styles.get(style_name, default_style)
                # Resolve common inline ASS overrides on top of the named style.
                for tag in inline:
                    color = re.search(r"\\(?:1?c)&H([0-9A-Fa-f]{8})&", tag)
                    size = re.search(r"\\fs([0-9]+(?:\.[0-9]+)?)", tag)
                    if color or size:
                        style = SubtitleStyle(
                            style.font_name, float(size.group(1)) if size else style.font_size,
                            "&H" + color.group(1) if color else style.primary_color,
                            style.bold or r"\b1" in tag, style.italic or r"\i1" in tag,
                            style.alignment, style.outline, style.shadow,
                        )
                cues.append(SubtitleCue(_ass_ms(fields["start"]), _ass_ms(fields["end"]), text, fields.get("name") or None, style))
    if not cues and "[Events]" not in content:
        raise ValueError("ASS file is missing an Events section")
    return sorted(cues, key=lambda cue: (cue.start_ms, cue.end_ms))


def export_ass(cues: list[SubtitleCue]) -> str:
    """Export cues with independent named ASS styles, preserving per-cue formatting."""
    ordered = sorted(cues, key=lambda item: (item.start_ms, item.end_ms))
    style_names: dict[SubtitleStyle, str] = {}
    for cue in ordered:
        style = cue.style or SubtitleStyle()
        if style not in style_names:
            style_names[style] = f"Style{len(style_names) + 1}"
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
    ]
    for style, name in style_names.items():
        lines.append(
            f"Style: {name},{style.font_name},{style.font_size:g},{style.primary_color},"
            f"&H000000FF,&H00000000,&H80000000,{-1 if style.bold else 0},"
            f"{-1 if style.italic else 0},1,{style.outline:g},{style.shadow:g},"
            f"{style.alignment},40,40,40,1"
        )
    lines.extend(["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"])
    for cue in ordered:
        text = cue.text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", r"\N").replace(",", r"\,")
        name = (cue.identifier or "").replace(",", "")
        style_name = style_names[cue.style or SubtitleStyle()]
        lines.append(f"Dialogue: 0,{_ass_stamp(cue.start_ms)},{_ass_stamp(cue.end_ms)},{style_name},{name},0,0,0,,{text}")
    return "\n".join(lines) + "\n"

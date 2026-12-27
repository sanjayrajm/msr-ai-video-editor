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

"""Versioned, atomic project persistence for audio placements and mix settings."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from creative.audio.sfx import SFXPlacement

PROJECT_VERSION = 1


@dataclass(frozen=True)
class AudioTrack:
    track_id: str
    name: str
    source_path: str
    start_frame: int = 0
    gain_db: float = 0.0
    muted: bool = False
    solo: bool = False

    def __post_init__(self) -> None:
        if not self.track_id.strip() or not self.name.strip() or not self.source_path.strip():
            raise ValueError("Audio track id, name and source path are required.")
        if isinstance(self.start_frame, bool) or self.start_frame < 0:
            raise ValueError("Audio track start frame must be non-negative.")
        if not -60.0 <= self.gain_db <= 24.0:
            raise ValueError("Audio track gain must be between -60 and 24 dB.")


@dataclass
class AudioProject:
    project_id: str
    name: str
    frame_rate_num: int
    frame_rate_den: int = 1
    placements: list[SFXPlacement] = field(default_factory=list)
    tracks: list[AudioTrack] = field(default_factory=list)
    master_gain_db: float = 0.0

    def __post_init__(self) -> None:
        if not self.project_id.strip() or not self.name.strip():
            raise ValueError("Project id and name are required.")
        if self.frame_rate_num <= 0 or self.frame_rate_den <= 0:
            raise ValueError("Project frame rate must be positive.")
        if not -60.0 <= self.master_gain_db <= 24.0:
            raise ValueError("Master gain must be between -60 and 24 dB.")


def _placement_dict(item: SFXPlacement) -> dict[str, Any]:
    return asdict(item)


def save_audio_project(project: AudioProject, path: str | Path) -> Path:
    """Save project JSON atomically; the previous file survives failed writes."""
    destination = Path(path).expanduser().resolve()
    if destination.suffix.lower() not in {".json", ".msraudio"}:
        raise ValueError("Audio project must use .json or .msraudio extension.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "msr-audio-project",
        "version": PROJECT_VERSION,
        "project": {
            "project_id": project.project_id,
            "name": project.name,
            "frame_rate_num": project.frame_rate_num,
            "frame_rate_den": project.frame_rate_den,
            "master_gain_db": project.master_gain_db,
            "placements": [_placement_dict(item) for item in project.placements],
            "tracks": [asdict(item) for item in project.tracks],
        },
    }
    fd, temporary_name = tempfile.mkstemp(prefix=f".{destination.name}.", dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def load_audio_project(path: str | Path) -> AudioProject:
    """Load and validate a supported project manifest."""
    source = Path(path).expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError("Project path must be a regular file.")
    payload = json.loads(source.read_text(encoding="utf-8"))
    if payload.get("schema") != "msr-audio-project":
        raise ValueError("File is not an MSR audio project.")
    if payload.get("version") != PROJECT_VERSION:
        raise ValueError(f"Unsupported audio project version: {payload.get('version')!r}")
    data = payload["project"]
    placements = [SFXPlacement(**item) for item in data.get("placements", [])]
    tracks = [AudioTrack(**item) for item in data.get("tracks", [])]
    return AudioProject(
        project_id=data["project_id"], name=data["name"],
        frame_rate_num=data["frame_rate_num"], frame_rate_den=data["frame_rate_den"],
        placements=placements, tracks=tracks, master_gain_db=data.get("master_gain_db", 0.0),
    )

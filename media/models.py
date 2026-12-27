"""Stable media asset models and serialization."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from typing import Any
import json

@dataclass
class MediaMetadata:
    format_name: str = ""
    duration: float = 0.0
    size_bytes: int = 0
    bit_rate: int | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    width: int | None = None
    height: int | None = None
    frame_rate_num: int | None = None
    frame_rate_den: int | None = None
    pixel_format: str | None = None
    sample_rate: int | None = None
    channels: int | None = None
    channel_layout: str | None = None
    has_video: bool = False
    has_audio: bool = False

@dataclass
class MediaAsset:
    id: str
    project_id: str
    original_path: str
    fingerprint: str
    media_type: str
    metadata: MediaMetadata
    import_status: str = "ready"
    thumbnail_path: str | None = None
    waveform_path: str | None = None
    proxy_path: str | None = None
    last_verified_at: str | None = None
    @classmethod
    def from_row(cls, row: Any) -> "MediaAsset":
        data=dict(row); data["metadata"]=MediaMetadata(**json.loads(data.pop("metadata_json")))
        return cls(**data)

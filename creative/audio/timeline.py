"""Frame-based SFX drag/drop payload and placement helpers."""
from __future__ import annotations
import json
from creative.audio.sfx import SFXPlacement

MIME_SFX_ASSET = "application/x-msr-sfx-asset"

def encode_sfx_drag(asset_id: str) -> bytes:
    if not asset_id or not asset_id.strip():
        raise ValueError("SFX asset id is required.")
    return json.dumps({"version": 1, "asset_id": asset_id}, separators=(",", ":")).encode("utf-8")

def decode_sfx_drag(payload: bytes) -> str:
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid SFX drag payload.") from exc
    if data.get("version") != 1 or not isinstance(data.get("asset_id"), str) or not data["asset_id"].strip():
        raise ValueError("Unsupported or incomplete SFX drag payload.")
    return data["asset_id"]

def placement_from_drop(asset_id: str, *, x_position: float, pixels_per_second: float,
                        frame_rate_num: int, frame_rate_den: int = 1,
                        duration_frames: int | None = None) -> SFXPlacement:
    """Convert a timeline drop coordinate to a frame-accurate placement."""
    if pixels_per_second <= 0 or frame_rate_num <= 0 or frame_rate_den <= 0:
        raise ValueError("Timeline scale and frame rate must be positive.")
    if x_position < 0:
        raise ValueError("Drop position cannot be negative.")
    start_frame = round((x_position / pixels_per_second) * frame_rate_num / frame_rate_den)
    duration = duration_frames if duration_frames is not None else max(1, round(frame_rate_num / frame_rate_den))
    return SFXPlacement(asset_id=asset_id, start_frame=start_frame, duration_frames=duration)

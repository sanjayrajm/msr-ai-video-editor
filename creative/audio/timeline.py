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


def append_sfx_placements_to_sequence(sequence, placements, asset_paths, *, track_name="SFX"):
    """Materialize Audio Studio placements as editable native timeline audio clips.

    The caller supplies catalog asset paths keyed by asset id. Repeated syncs are
    idempotent: a placement signature is stored in each clip's creative settings.
    """
    from timeline.model.entities import Clip, Track

    track = next((item for item in sequence.tracks
                  if item.kind == "audio" and item.name == track_name), None)
    if track is None:
        track = Track.create(track_name, "audio")
        sequence.tracks.append(track)
    existing = {
        tuple(signature) if isinstance(signature, list) else signature
        for clip in track.clips
        if (signature := clip.creative_settings.get("audio_studio_placement")) is not None
    }
    added = []
    for placement in placements:
        if placement.asset_id not in asset_paths:
            raise ValueError(f"Missing local media path for SFX asset: {placement.asset_id}")
        signature = (placement.asset_id, placement.start_frame, placement.duration_frames,
                     placement.gain_db, placement.fade_in_frames, placement.fade_out_frames)
        if signature in existing:
            continue
        clip = Clip.create(placement.asset_id, placement.start_frame, 0,
                           placement.duration_frames, placement.asset_id)
        clip.creative_settings.update({
            "audio_studio_placement": signature,
            "gain_db": placement.gain_db,
            "fade_in_frames": placement.fade_in_frames,
            "fade_out_frames": placement.fade_out_frames,
        })
        track.clips.append(clip)
        existing.add(signature)
        added.append(clip)
    track.clips.sort(key=lambda item: (item.position, item.id))
    return added

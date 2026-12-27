"""Frame-based clip editing and snapping operations."""
from __future__ import annotations
from timeline.model.entities import Clip,Track,Sequence

def _editable(track: Track):
    if track.locked: raise PermissionError(f"Track '{track.name}' is locked")

def insert_clip(track: Track,clip: Clip) -> None:
    _editable(track)
    if any(c.id==clip.id for c in track.clips): raise ValueError("Clip already exists on track")
    if any(not (clip.end<=c.position or clip.position>=c.end) for c in track.clips): raise ValueError("Clip overlaps an existing clip")
    track.clips.append(clip); track.clips.sort(key=lambda c:c.position)

def move_clip(track: Track,clip_id: str,position: int) -> None:
    _editable(track)
    if position<0: raise ValueError("Clip position cannot be negative")
    clip=find_clip(track,clip_id); old=clip.position; clip.position=position
    if any(c.id!=clip_id and not (clip.end<=c.position or clip.position>=c.end) for c in track.clips): clip.position=old; raise ValueError("Move would overlap another clip")
    track.clips.sort(key=lambda c:c.position)

def trim_clip(track: Track,clip_id: str,source_in: int | None=None,source_out: int | None=None) -> None:
    _editable(track); clip=find_clip(track,clip_id); new_in=clip.source_in if source_in is None else source_in; new_out=clip.source_out if source_out is None else source_out
    if new_in<0 or new_out<=new_in: raise ValueError("Trim must retain a positive source range")
    old=(clip.source_in,clip.source_out); clip.source_in,clip.source_out=new_in,new_out
    if any(c.id!=clip_id and not (clip.end<=c.position or clip.position>=c.end) for c in track.clips): clip.source_in,clip.source_out=old; raise ValueError("Trim would overlap another clip")

def split_clip(track: Track,clip_id: str,at_frame: int) -> Clip:
    _editable(track); clip=find_clip(track,clip_id)
    if at_frame<=clip.position or at_frame>=clip.end: raise ValueError("Split point must be inside the clip")
    offset=at_frame-clip.position; right=Clip.create(clip.media_id,at_frame,clip.source_in+offset,clip.source_out,clip.name+" (split)")
    clip.source_out=clip.source_in+offset; track.clips.append(right); track.clips.sort(key=lambda c:c.position); return right

def duplicate_clip(track: Track,clip_id: str,position: int | None=None) -> Clip:
    _editable(track); source=find_clip(track,clip_id); clone=Clip.create(source.media_id,source.end if position is None else position,source.source_in,source.source_out,source.name+" copy")
    clone.enabled=source.enabled; clone.volume=list(source.volume); clone.opacity=list(source.opacity); insert_clip(track,clone); return clone

def delete_clip(track: Track,clip_id: str) -> Clip:
    _editable(track); clip=find_clip(track,clip_id); track.clips.remove(clip); return clip

def ripple_delete(track: Track,clip_id: str) -> Clip:
    clip=delete_clip(track,clip_id)
    for other in track.clips:
        if other.position>=clip.end: other.position-=clip.duration
    return clip

def find_clip(track: Track,clip_id: str) -> Clip:
    for clip in track.clips:
        if clip.id==clip_id: return clip
    raise KeyError(f"Clip not found: {clip_id}")

def snap_frame(frame: int,candidates: list[int],threshold: int=5) -> int:
    close=[point for point in candidates if abs(point-frame)<=threshold]
    return min(close,key=lambda point:abs(point-frame)) if close else frame

def snapping_points(sequence: Sequence,exclude_clip_id: str | None=None) -> list[int]:
    points={0,sequence.duration_frames}
    for track in sequence.tracks:
        for clip in track.clips:
            if clip.id!=exclude_clip_id: points.update((clip.position,clip.end))
    points.update(marker.frame for marker in sequence.markers)
    return sorted(points)

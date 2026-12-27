"""Frame-based clip editing and snapping operations."""
from __future__ import annotations
from timeline.model.entities import Clip,Track,Sequence\nfrom fractions import Fraction

def seconds_to_frames(seconds: Fraction | float,sequence: Sequence) -> int:\n    return round(Fraction(str(seconds))*sequence.frame_rate)\n\ndef frames_to_seconds(frames: int,sequence: Sequence) -> Fraction:\n    return Fraction(frames*sequence.fps_den,sequence.fps_num)\n\ndef _editable(track: Track):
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

def slip_clip(track: Track,clip_id: str,delta: int) -> None:
    _editable(track); clip=find_clip(track,clip_id)
    if clip.source_in+delta<0: raise ValueError("Slip would move source-in before frame zero")
    clip.source_in+=delta; clip.source_out+=delta

def roll_edit(track: Track,left_clip_id: str,right_clip_id: str,delta: int) -> None:
    _editable(track); left=find_clip(track,left_clip_id); right=find_clip(track,right_clip_id)
    if left.end!=right.position: raise ValueError("Roll edit requires adjacent clips")
    if left.source_out+delta<=left.source_in or right.source_in+delta<0 or right.source_in+delta>=right.source_out:
        raise ValueError("Roll edit would create an invalid source range")
    left.source_out+=delta; right.source_in+=delta; right.position+=delta

def slide_clip(track: Track,clip_id: str,delta: int) -> None:
    _editable(track); clip=find_clip(track,clip_id)
    previous=max((c for c in track.clips if c.end==clip.position),key=lambda c:c.end,default=None)
    following=min((c for c in track.clips if c.position==clip.end),key=lambda c:c.position,default=None)
    if previous is None or following is None: raise ValueError("Slide requires adjacent clips on both sides")
    if clip.position+delta<previous.position+1 or clip.end+delta>following.end-1: raise ValueError("Slide would exceed neighboring clip handles")
    if previous.source_out+delta<=previous.source_in or following.source_in+delta<0: raise ValueError("Slide would create invalid source ranges")
    previous.source_out+=delta; clip.position+=delta; following.position+=delta; following.source_in+=delta

def group_clips(tracks: list[Track],clip_ids: set[str],group_id: str) -> None:
    found=[]
    for track in tracks:
        for clip in track.clips:
            if clip.id in clip_ids: found.append(clip)
    if len(found)!=len(clip_ids): raise KeyError("One or more clips to group were not found")
    for clip in found: clip.group_id=group_id

def set_keyframe(clip: Clip,property_name: str,frame: int,value: float,interpolation: str="linear") -> None:
    if property_name not in {"volume","opacity"}: raise ValueError("Unsupported keyframe property")
    if frame<0: raise ValueError("Keyframe frame cannot be negative")
    from timeline.model.entities import Keyframe
    keys=getattr(clip,property_name)
    keys[:]=[key for key in keys if key.frame!=frame]
    keys.append(Keyframe(frame,value,interpolation)); keys.sort(key=lambda key:key.frame

)

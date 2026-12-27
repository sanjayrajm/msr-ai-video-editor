"""Timeline invariants and actionable diagnostics."""
from dataclasses import dataclass
from timeline.model.entities import Sequence

@dataclass
class ValidationIssue:
    code: str
    message: str
    track_id: str | None=None
    clip_id: str | None=None

class TimelineValidator:
    def validate(self,sequence: Sequence,known_media_ids: set[str] | None=None) -> list[ValidationIssue]:
        issues=[]
        if sequence.fps_num<=0 or sequence.fps_den<=0: issues.append(ValidationIssue("invalid_timebase","Sequence frame rate must be positive"))
        if sequence.width<=0 or sequence.height<=0: issues.append(ValidationIssue("invalid_dimensions","Sequence dimensions must be positive"))
        track_ids=set()
        for track in sequence.tracks:
            if track.id in track_ids: issues.append(ValidationIssue("duplicate_track_id",f"Duplicate track ID {track.id}",track.id))
            track_ids.add(track.id)
            if track.kind not in {"video","audio"}: issues.append(ValidationIssue("invalid_track_kind",f"Unsupported track kind {track.kind}",track.id))
            ids=set(); ordered=sorted(track.clips,key=lambda c:(c.position,c.id))
            for i,clip in enumerate(ordered):
                if clip.id in ids: issues.append(ValidationIssue("duplicate_clip_id",f"Duplicate clip ID {clip.id}",track.id,clip.id))
                ids.add(clip.id)
                if clip.position<0 or clip.source_in<0 or clip.source_out<=clip.source_in: issues.append(ValidationIssue("invalid_clip_range",f"Clip {clip.name} has an invalid frame range",track.id,clip.id))
                if known_media_ids is not None and clip.media_id not in known_media_ids: issues.append(ValidationIssue("missing_media",f"Clip {clip.name} references missing media {clip.media_id}",track.id,clip.id))
                if i and ordered[i-1].end>clip.position: issues.append(ValidationIssue("clip_overlap",f"Clips {ordered[i-1].name} and {clip.name} overlap on track {track.name}",track.id,clip.id))
                for key in clip.volume+clip.opacity:
                    if key.frame<0 or key.frame>clip.duration: issues.append(ValidationIssue("invalid_keyframe","Keyframe frame must be within clip duration",track.id,clip.id))
        clip_ids={clip.id for track in sequence.tracks for clip in track.clips}
        for transition in sequence.transitions:
            if transition.duration<=0: issues.append(ValidationIssue("invalid_transition","Transition duration must be positive"))
            if transition.left_clip_id not in clip_ids or transition.right_clip_id not in clip_ids: issues.append(ValidationIssue("missing_transition_clip","Transition references a missing clip"))
        for marker in sequence.markers:
            if marker.frame<0: issues.append(ValidationIssue("invalid_marker","Marker frame cannot be negative"))
        return issues

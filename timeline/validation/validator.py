"""Timeline invariants and actionable diagnostics."""
from dataclasses import dataclass
import math

from timeline.model.entities import Sequence


@dataclass
class ValidationIssue:
    code: str
    message: str
    track_id: str | None = None
    clip_id: str | None = None


class TimelineValidator:
    """Validate structural references and frame-accurate timeline invariants."""

    def validate(self, sequence: Sequence, known_media_ids: set[str] | None = None) -> list[ValidationIssue]:
        issues = []
        if sequence.fps_num <= 0 or sequence.fps_den <= 0:
            issues.append(ValidationIssue("invalid_timebase", "Sequence frame rate must be positive"))
        if sequence.width <= 0 or sequence.height <= 0:
            issues.append(ValidationIssue("invalid_dimensions", "Sequence dimensions must be positive"))

        track_ids = set()
        clip_ids = set()
        clip_locations = {}
        for track in sequence.tracks:
            if track.id in track_ids:
                issues.append(ValidationIssue("duplicate_track_id", f"Duplicate track ID {track.id}", track.id))
            track_ids.add(track.id)
            if track.kind not in {"video", "audio"}:
                issues.append(ValidationIssue("invalid_track_kind", f"Unsupported track kind {track.kind}", track.id))
            local_ids = set()
            ordered = sorted(track.clips, key=lambda clip: (clip.position, clip.id))
            for index, clip in enumerate(ordered):
                if clip.id in local_ids or clip.id in clip_ids:
                    issues.append(ValidationIssue("duplicate_clip_id", f"Duplicate clip ID {clip.id}", track.id, clip.id))
                local_ids.add(clip.id)
                clip_ids.add(clip.id)
                clip_locations[clip.id] = (track, clip)
                if (isinstance(clip.position, bool) or not isinstance(clip.position, int)
                        or isinstance(clip.source_in, bool) or not isinstance(clip.source_in, int)
                        or isinstance(clip.source_out, bool) or not isinstance(clip.source_out, int)
                        or clip.position < 0 or clip.source_in < 0 or clip.source_out <= clip.source_in):
                    issues.append(ValidationIssue("invalid_clip_range", f"Clip {clip.name} has an invalid frame range", track.id, clip.id))
                if known_media_ids is not None and clip.media_id not in known_media_ids:
                    issues.append(ValidationIssue("missing_media", f"Clip {clip.name} references missing media {clip.media_id}", track.id, clip.id))
                if index and ordered[index - 1].end > clip.position:
                    issues.append(ValidationIssue("clip_overlap", f"Clips {ordered[index - 1].name} and {clip.name} overlap on track {track.name}", track.id, clip.id))
                for property_name in ("volume", "opacity"):
                    for keyframe in getattr(clip, property_name):
                        if (isinstance(keyframe.frame, bool) or not isinstance(keyframe.frame, int)
                                or keyframe.frame < 0 or keyframe.frame > clip.duration):
                            issues.append(ValidationIssue("invalid_keyframe", "Keyframe frame must be within clip duration", track.id, clip.id))
                        if not math.isfinite(float(keyframe.value)):
                            issues.append(ValidationIssue("invalid_keyframe_value", "Keyframe value must be finite", track.id, clip.id))
                        if keyframe.interpolation not in {"linear", "hold", "bezier"}:
                            issues.append(ValidationIssue("invalid_keyframe_interpolation", f"Unsupported keyframe interpolation: {keyframe.interpolation}", track.id, clip.id))

        nested_ids = set()
        for nested in sequence.nested_sequence_refs:
            if not nested.id or nested.id in nested_ids:
                issues.append(ValidationIssue("duplicate_nested_sequence_ref", f"Missing or duplicate nested sequence reference ID {nested.id}"))
            nested_ids.add(nested.id)
            if not nested.sequence_id:
                issues.append(ValidationIssue("missing_nested_sequence_id", "Nested sequence reference must identify a child sequence"))
            elif nested.sequence_id == sequence.id:
                issues.append(ValidationIssue("self_nested_sequence", "A sequence cannot directly contain itself"))
            if (isinstance(nested.position, bool) or not isinstance(nested.position, int)
                    or isinstance(nested.source_in, bool) or not isinstance(nested.source_in, int)
                    or isinstance(nested.source_out, bool) or not isinstance(nested.source_out, int)
                    or nested.position < 0 or nested.source_in < 0 or nested.source_out <= nested.source_in):
                issues.append(ValidationIssue("invalid_nested_sequence_range", f"Nested sequence reference {nested.id} has an invalid frame range"))

        marker_ids = set()
        for marker in sequence.markers:
            if marker.id in marker_ids:
                issues.append(ValidationIssue("duplicate_marker_id", f"Duplicate marker ID {marker.id}"))
            marker_ids.add(marker.id)
            if isinstance(marker.frame, bool) or not isinstance(marker.frame, int) or marker.frame < 0:
                issues.append(ValidationIssue("invalid_marker", "Marker frame must be a non-negative integer"))

        transition_ids = set()
        supported_transitions = {"cut", "crossfade", "dissolve", "wipe_left", "wipe_right"}
        for transition in sequence.transitions:
            if transition.id in transition_ids:
                issues.append(ValidationIssue("duplicate_transition_id", f"Duplicate transition ID {transition.id}"))
            transition_ids.add(transition.id)
            if transition.duration <= 0:
                issues.append(ValidationIssue("invalid_transition", "Transition duration must be positive"))
            if transition.kind not in supported_transitions:
                issues.append(ValidationIssue("invalid_transition_kind", f"Unsupported transition type {transition.kind}"))
            left = clip_locations.get(transition.left_clip_id)
            right = clip_locations.get(transition.right_clip_id)
            if left is None or right is None:
                issues.append(ValidationIssue("missing_transition_clip", "Transition references a missing clip"))
            elif left[0].id != right[0].id or left[0].kind != "video":
                issues.append(ValidationIssue("invalid_transition_tracks", "Transitions must connect clips on the same video track"))
            elif left[1].end != right[1].position:
                issues.append(ValidationIssue("non_adjacent_transition", "Transition clips must be contiguous on the timeline"))

        return issues

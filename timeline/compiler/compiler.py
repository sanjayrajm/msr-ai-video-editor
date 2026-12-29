""""Compile validated sequence data to a renderer-neutral intermediate representation."""
from collections.abc import Mapping

from timeline.model.entities import Sequence
from timeline.validation.validator import TimelineValidator


class TimelineCompileError(RuntimeError):
    pass


class TimelineCompiler:
    def __init__(self, validator=None):
        self.validator = validator or TimelineValidator()

    def compile(self, sequence: Sequence, known_media_ids: set[str] | None = None) -> dict:
        issues = self.validator.validate(sequence, known_media_ids)
        if issues:
            raise TimelineCompileError("Timeline cannot compile: " + "; ".join(i.message for i in issues))
        tracks = []
        for track in sequence.tracks:
            tracks.append({
                "id": track.id,
                "kind": track.kind,
                "muted": track.muted,
                "solo": track.solo,
                "visible": track.visible,
                "locked": track.locked,
                "clips": [{
                    "id": c.id,
                    "media_id": c.media_id,
                    "timeline_start": c.position,
                    "timeline_end": c.end,
                    "source_in": c.source_in,
                    "source_out": c.source_out,
                    "enabled": c.enabled,
                    "group_id": c.group_id,
                    "volume_keyframes": [vars(k) for k in c.volume],
                    "opacity_keyframes": [vars(k) for k in c.opacity],
                } for c in sorted(track.clips, key=lambda x: x.position)],
            })
        return {
            "schema": "msr.render-ir",
            "version": 1,
            "sequence": {
                "id": sequence.id,
                "name": sequence.name,
                "fps_num": sequence.fps_num,
                "fps_den": sequence.fps_den,
                "width": sequence.width,
                "height": sequence.height,
                "duration_frames": sequence.duration_frames,
            },
            "tracks": tracks,
            "markers": [vars(m) for m in sequence.markers],
            "transitions": [vars(t) for t in sequence.transitions],
            "nested_sequences": sequence.nested_sequences,
            "nested_sequence_refs": [item.to_dict() for item in sequence.nested_sequence_refs],
        }

    def compile_recursive(
        self,
        sequence: Sequence,
        sequence_lookup: Mapping[str, Sequence],
        known_media_ids: set[str] | None = None,
    ) -> dict:
        """Compile a sequence and resolve its enabled child references recursively.

        Child source ranges are checked against the referenced child's duration.
        This produces nested render IR only; it does not claim that the FFmpeg
        renderer can yet composite nested sequence output.
        """
        def visit(current: Sequence, ancestry: tuple[str, ...]) -> dict:
            if current.id in ancestry:
                chain = " -> ".join((*ancestry, current.id))
                raise TimelineCompileError(f"Circular nested sequence reference: {chain}")

            ir = self.compile(current, known_media_ids)
            resolved = []
            next_ancestry = (*ancestry, current.id)
            for ref in current.nested_sequence_refs:
                item = {"reference": ref.to_dict(), "enabled": ref.enabled}
                if ref.enabled:
                    # Check the active traversal path before lookup: an ancestor
                    # may be absent from sequence_lookup but is still a cycle.
                    if ref.sequence_id in next_ancestry:
                        chain = " -> ".join((*next_ancestry, ref.sequence_id))
                        raise TimelineCompileError(f"Circular nested sequence reference: {chain}")
                    child = sequence_lookup.get(ref.sequence_id)
                    if child is None:
                        raise TimelineCompileError(
                            f"Nested sequence {ref.sequence_id} referenced by {current.name} was not found"
                        )
                    if child.id != ref.sequence_id:
                        raise TimelineCompileError(
                            f"Nested sequence lookup key {ref.sequence_id} does not match child ID {child.id}"
                        )
                    if ref.source_out > child.duration_frames:
                        raise TimelineCompileError(
                            f"Nested sequence range for {ref.name} exceeds child sequence duration"
                        )
                    item["child"] = visit(child, next_ancestry)
                resolved.append(item)
            ir["resolved_nested_sequences"] = resolved
            return ir

        return visit(sequence, ())

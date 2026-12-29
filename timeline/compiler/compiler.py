"""Compile validated sequence data to a renderer-neutral intermediate representation."""
from timeline.model.entities import Sequence
from timeline.validation.validator import TimelineValidator

class TimelineCompileError(RuntimeError): pass

class TimelineCompiler:
    def __init__(self,validator=None): self.validator=validator or TimelineValidator()
    def compile(self,sequence: Sequence,known_media_ids: set[str] | None=None) -> dict:
        issues=self.validator.validate(sequence,known_media_ids)
        if issues: raise TimelineCompileError("Timeline cannot compile: "+"; ".join(i.message for i in issues))
        tracks=[]
        for track in sequence.tracks:
            tracks.append({"id":track.id,"kind":track.kind,"muted":track.muted,"solo":track.solo,"visible":track.visible,"locked":track.locked,"clips":[{"id":c.id,"media_id":c.media_id,"timeline_start":c.position,"timeline_end":c.end,"source_in":c.source_in,"source_out":c.source_out,"enabled":c.enabled,"group_id":c.group_id,"volume_keyframes":[vars(k) for k in c.volume],"opacity_keyframes":[vars(k) for k in c.opacity]} for c in sorted(track.clips,key=lambda x:x.position)]})
        return {"schema":"msr.render-ir","version":1,"sequence":{"id":sequence.id,"name":sequence.name,"fps_num":sequence.fps_num,"fps_den":sequence.fps_den,"width":sequence.width,"height":sequence.height,"duration_frames":sequence.duration_frames},"tracks":tracks,"markers":[vars(m) for m in sequence.markers],"transitions":[vars(t) for t in sequence.transitions],"nested_sequences":sequence.nested_sequences,"nested_sequence_refs":[item.to_dict() for item in sequence.nested_sequence_refs]}

"""Command protocol and deterministic history stack."""
from __future__ import annotations
from collections.abc import Callable

class Command:
    def execute(self): raise NotImplementedError
    def undo(self): raise NotImplementedError

class CommandHistory:
    def __init__(self,on_change: Callable[[],None] | None=None): self.undo_stack=[]; self.redo_stack=[]; self.on_change=on_change
    def execute(self,command: Command): command.execute(); self.undo_stack.append(command); self.redo_stack.clear(); self._changed()
    def undo(self):
        if not self.undo_stack: return False
        command=self.undo_stack.pop(); command.undo(); self.redo_stack.append(command); self._changed(); return True
    def redo(self):
        if not self.redo_stack: return False
        command=self.redo_stack.pop(); command.execute(); self.undo_stack.append(command); self._changed(); return True
    def _changed(self):
        if self.on_change: self.on_change()

class CallableCommand(Command):
    def __init__(self,do,undo): self._do,self._undo=do,undo
    def execute(self): self._do()
    def undo(self): self._undo()


class SnapshotCommand(Command):
    """Undoable sequence mutation while preserving live Track/Clip identities."""
    def __init__(self, sequence, mutate):
        from copy import deepcopy
        self.sequence = sequence
        self.mutate = mutate
        self._deepcopy = deepcopy
        self._before = None
        self._after = None
        self._tracks = {}
        self._clips = {}
        self._markers = {}
        self._transitions = {}
        self._remember_objects()

    def _remember_objects(self):
        for track in self.sequence.tracks:
            self._tracks[track.id] = track
            for clip in track.clips:
                self._clips[clip.id] = clip
        for marker in self.sequence.markers:
            self._markers[marker.id] = marker
        for transition in self.sequence.transitions:
            self._transitions[transition.id] = transition

    def _copy_fields(self, target, source, excluded=()):
        values = self._deepcopy(source.__dict__)
        for key in excluded:
            values.pop(key, None)
        target.__dict__.clear()
        target.__dict__.update(values)

    def _restore(self, snapshot):
        state = self._deepcopy(snapshot.__dict__)
        restored_tracks = []
        for source_track in state["tracks"]:
            track = self._tracks.setdefault(source_track.id, source_track)
            restored_clips = []
            for source_clip in source_track.clips:
                clip = self._clips.setdefault(source_clip.id, source_clip)
                self._copy_fields(clip, source_clip)
                restored_clips.append(clip)
            self._copy_fields(track, source_track, excluded=("clips",))
            track.clips = restored_clips
            restored_tracks.append(track)
        restored_markers = []
        for source_marker in state.get("markers", []):
            marker = self._markers.setdefault(source_marker.id, source_marker)
            self._copy_fields(marker, source_marker)
            restored_markers.append(marker)
        restored_transitions = []
        for source_transition in state.get("transitions", []):
            transition = self._transitions.setdefault(source_transition.id, source_transition)
            self._copy_fields(transition, source_transition)
            restored_transitions.append(transition)
        for key, value in state.items():
            if key not in {"tracks", "markers", "transitions"}:
                setattr(self.sequence, key, value)
        self.sequence.tracks = restored_tracks
        self.sequence.markers = restored_markers
        self.sequence.transitions = restored_transitions
        self._remember_objects()

    def execute(self):
        if self._after is not None:
            self._restore(self._after)
            return
        self._before = self._deepcopy(self.sequence)
        try:
            self.mutate()
            self._after = self._deepcopy(self.sequence)
            self._remember_objects()
        except Exception:
            self._restore(self._before)
            raise

    def undo(self):
        if self._before is None:
            raise RuntimeError("Cannot undo a command that has not executed")
        self._restore(self._before)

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
    """Undoable command for mutations spanning multiple timeline entities.

    The command snapshots the sequence before and after the first execution.
    Restoring the snapshot keeps the Sequence object identity stable while
    replacing its mutable contents, so UI selections should be refreshed.
    """
    def __init__(self, sequence, mutate):
        from copy import deepcopy
        self.sequence = sequence
        self.mutate = mutate
        self._deepcopy = deepcopy
        self._before = None
        self._after = None

    def _restore(self, snapshot):
        restored = self._deepcopy(snapshot)
        self.sequence.__dict__.clear()
        self.sequence.__dict__.update(restored.__dict__)

    def execute(self):
        if self._after is not None:
            self._restore(self._after)
            return
        self._before = self._deepcopy(self.sequence)
        try:
            self.mutate()
            self._after = self._deepcopy(self.sequence)
        except Exception:
            self._restore(self._before)
            raise

    def undo(self):
        if self._before is None:
            raise RuntimeError("Cannot undo a command that has not executed")
        self._restore(self._before)

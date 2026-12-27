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

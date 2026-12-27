"""Timeline command facade with validation-aware undo/redo history."""
from timeline.commands.base import CommandHistory
from timeline.model.entities import Sequence
from timeline.validation.validator import TimelineValidator

class TimelineService:
    def __init__(self,sequence: Sequence,on_change=None):
        self.sequence=sequence; self.history=CommandHistory(on_change); self.validator=TimelineValidator()
    def execute(self,command):
        command.execute()
        issues=self.validator.validate(self.sequence)
        if issues:
            command.undo()
            raise ValueError("; ".join(issue.message for issue in issues))
        self.history.undo_stack.append(command); self.history.redo_stack.clear(); self.history._changed()
    def undo(self):
        changed=self.history.undo()
        issues=self.validator.validate(self.sequence)
        if issues: raise ValueError("; ".join(issue.message for issue in issues))
        return changed
    def redo(self):
        changed=self.history.redo()
        issues=self.validator.validate(self.sequence)
        if issues: raise ValueError("; ".join(issue.message for issue in issues))
        return changed
    def validate(self,known_media_ids=None):
        issues=self.validator.validate(self.sequence,known_media_ids)
        if issues: raise ValueError("; ".join(issue.message for issue in issues))
        return issues

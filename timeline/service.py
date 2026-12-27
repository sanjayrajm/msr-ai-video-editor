"""Timeline command facade and history."""
from timeline.commands.base import CommandHistory
from timeline.model.entities import Sequence
from timeline.validation.validator import TimelineValidator

class TimelineService:
    def __init__(self,sequence: Sequence,on_change=None): self.sequence=sequence; self.history=CommandHistory(on_change); self.validator=TimelineValidator()
    def execute(self,command): self.history.execute(command); self.validate()
    def undo(self): changed=self.history.undo(); self.validate(); return changed
    def redo(self): changed=self.history.redo(); self.validate(); return changed
    def validate(self,known_media_ids=None):
        issues=self.validator.validate(self.sequence,known_media_ids)
        if issues: raise ValueError("; ".join(issue.message for issue in issues))
        return issues

"""Timeline command facade with transactional validation-aware undo/redo."""
from timeline.commands.base import CommandHistory
from timeline.model.entities import Sequence
from timeline.validation.validator import TimelineValidator


class TimelineService:
    def __init__(self, sequence: Sequence, on_change=None):
        self.sequence = sequence
        self.history = CommandHistory(on_change)
        self.validator = TimelineValidator()

    def _issues(self):
        return self.validator.validate(self.sequence)

    @staticmethod
    def _message(issues):
        return "; ".join(issue.message for issue in issues)

    def execute(self, command):
        command.execute()
        issues = self._issues()
        if issues:
            command.undo()
            raise ValueError(self._message(issues))
        self.history.undo_stack.append(command)
        self.history.redo_stack.clear()
        self.history._changed()

    def undo(self):
        if not self.history.undo_stack:
            return False
        command = self.history.undo_stack[-1]
        command.undo()
        issues = self._issues()
        if issues:
            # Keep history and document unchanged when an undo would violate
            # the model invariants.
            command.execute()
            raise ValueError(self._message(issues))
        self.history.undo_stack.pop()
        self.history.redo_stack.append(command)
        self.history._changed()
        return True

    def redo(self):
        if not self.history.redo_stack:
            return False
        command = self.history.redo_stack[-1]
        command.execute()
        issues = self._issues()
        if issues:
            command.undo()
            raise ValueError(self._message(issues))
        self.history.redo_stack.pop()
        self.history.undo_stack.append(command)
        self.history._changed()
        return True

    def validate(self, known_media_ids=None):
        issues = self.validator.validate(self.sequence, known_media_ids)
        if issues:
            raise ValueError(self._message(issues))
        return issues

"""Cancellable background execution for derived-media tasks."""
from __future__ import annotations
from threading import Event
from collections.abc import Callable
from PySide6.QtCore import QThread, Signal

class MediaJobThread(QThread):
    succeeded = Signal(str)
    failed = Signal(str)
    def __init__(self, task: Callable[[Callable[[], bool]], object], parent=None):
        super().__init__(parent); self.task=task; self._cancel=Event()
    def cancel(self): self._cancel.set()
    def run(self):
        try:
            result=self.task(self._cancel.is_set)
            if self._cancel.is_set(): return
            self.succeeded.emit(str(result))
        except Exception as exc: self.failed.emit(str(exc))

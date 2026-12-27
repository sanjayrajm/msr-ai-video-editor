"""Cancellable, retryable background AI job orchestration."""
from __future__ import annotations
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event, RLock
from typing import Any, Callable
import uuid
from ai.models import JobSnapshot, JobState

class JobCancelled(Exception):
    """Raised when a job cooperatively observes cancellation."""

class JobContext:
    def __init__(self, cancel_event: Event, update: Callable[[float, str], None]):
        self._cancel_event, self._update = cancel_event, update
    @property
    def cancelled(self) -> bool: return self._cancel_event.is_set()
    def check_cancelled(self) -> None:
        if self.cancelled: raise JobCancelled("Job cancelled")
    def report(self, progress: float, message: str = "") -> None:
        self.check_cancelled()
        self._update(max(0.0, min(1.0, float(progress))), message)

class AIJobManager:
    def __init__(self, max_workers: int = 2):
        if max_workers < 1: raise ValueError("max_workers must be positive")
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="msr-ai")
        self._jobs: dict[str, JobSnapshot] = {}
        self._events: dict[str, Event] = {}
        self._futures: dict[str, Future] = {}
        self._lock = RLock()
        self._closed = False

    def submit(self, name: str, task: Callable[[JobContext], Any], retries: int = 0, job_id: str | None = None) -> str:
        if retries < 0: raise ValueError("retries cannot be negative")
        with self._lock:
            if self._closed: raise RuntimeError("Job manager is shut down")
            identifier = job_id or str(uuid.uuid4())
            if identifier in self._jobs and self._jobs[identifier].state not in {JobState.FAILED, JobState.CANCELLED}:
                raise ValueError("Job ID is already active or completed")
            self._jobs[identifier] = JobSnapshot(identifier, name, JobState.QUEUED)
            event = Event(); self._events[identifier] = event
            future = self._pool.submit(self._run, identifier, task, retries, event)
            self._futures[identifier] = future
            return identifier

    def _run(self, identifier: str, task: Callable[[JobContext], Any], retries: int, event: Event) -> None:
        def update(progress: float, message: str) -> None:
            with self._lock:
                snap = self._jobs[identifier]; snap.progress = progress; snap.message = message
        with self._lock: self._jobs[identifier].state = JobState.RUNNING
        for attempt in range(1, retries + 2):
            with self._lock: self._jobs[identifier].attempt = attempt
            try:
                result = task(JobContext(event, update))
                if event.is_set(): raise JobCancelled("Job cancelled")
                with self._lock:
                    snap = self._jobs[identifier]; snap.result = result; snap.progress = 1.0
                    snap.state = JobState.SUCCEEDED; snap.message = "Completed"
                return
            except JobCancelled:
                with self._lock:
                    snap = self._jobs[identifier]; snap.state = JobState.CANCELLED; snap.message = "Cancelled"
                return
            except Exception as exc:
                if event.is_set():
                    with self._lock:
                        snap = self._jobs[identifier]; snap.state = JobState.CANCELLED; snap.message = "Cancelled"
                    return
                if attempt <= retries: continue
                with self._lock:
                    snap = self._jobs[identifier]; snap.state = JobState.FAILED
                    snap.error = f"{type(exc).__name__}: {exc}"; snap.message = "Failed"
                return

    def cancel(self, identifier: str) -> bool:
        with self._lock:
            if identifier not in self._jobs: raise KeyError(identifier)
            snap = self._jobs[identifier]
            if snap.state not in {JobState.QUEUED, JobState.RUNNING}: return False
            snap.state = JobState.CANCELLING; self._events[identifier].set()
            self._futures[identifier].cancel()
            if self._futures[identifier].cancelled(): snap.state = JobState.CANCELLED
            return True

    def snapshot(self, identifier: str) -> JobSnapshot:
        with self._lock:
            if identifier not in self._jobs: raise KeyError(identifier)
            s = self._jobs[identifier]
            return JobSnapshot(s.id, s.name, s.state, s.progress, s.message, s.attempt, s.result, s.error)

    def list_jobs(self) -> list[JobSnapshot]:
        with self._lock: ids = list(self._jobs)
        return [self.snapshot(i) for i in ids]

    def resume(self, identifier: str, task: Callable[[JobContext], Any], retries: int = 0) -> str:
        with self._lock:
            if identifier not in self._jobs or self._jobs[identifier].state not in {JobState.FAILED, JobState.CANCELLED}:
                raise ValueError("Only failed or cancelled jobs can be resumed")
            name = self._jobs[identifier].name
        return self.submit(name, task, retries=retries, job_id=identifier)

    def shutdown(self, wait: bool = True) -> None:
        with self._lock:
            self._closed = True
            for event in self._events.values(): event.set()
        self._pool.shutdown(wait=wait, cancel_futures=True)

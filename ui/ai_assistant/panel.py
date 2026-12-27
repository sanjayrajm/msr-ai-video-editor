"""Desktop AI job monitor and explicit edit-plan review panel."""
from __future__ import annotations\nfrom pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget
from ai.models import JobState
from ai.edit_plans.plans import EditPlan, PlanState
from ai.orchestrator.manager import AIJobManager

class AIAssistantPanel(QWidget):
    def __init__(self, parent=None, apply_plan_callback=None):
        super().__init__(parent)
        self.apply_plan_callback = apply_plan_callback; self.manager = AIJobManager(); self.plans: dict[str, EditPlan] = {}; self.known_asset_ids: set[str] = set()
        root = QVBoxLayout(self)
        root.addWidget(QLabel("<h2>AI Assistant</h2><p>Local-first analysis · review every proposed edit before approval</p>"))
        split = QSplitter(); jobs_widget = QWidget(); jl = QVBoxLayout(jobs_widget); jl.addWidget(QLabel("Analysis jobs"))
        self.jobs = QListWidget(); self.jobs.currentRowChanged.connect(self._show_job); jl.addWidget(self.jobs); self.job_details = QLabel("Select a job to inspect its result."); self.job_details.setWordWrap(True); jl.addWidget(self.job_details); job_actions = QHBoxLayout()
        scene = QPushButton("Scan scenes"); scene.clicked.connect(self.scan_scenes); job_actions.addWidget(scene)
        speech = QPushButton("Transcribe audio"); speech.clicked.connect(self.transcribe_audio); job_actions.addWidget(speech)
        refresh = QPushButton("Refresh jobs"); refresh.clicked.connect(self.refresh_jobs); job_actions.addWidget(refresh)
        cancel = QPushButton("Cancel selected"); cancel.clicked.connect(self.cancel_selected); job_actions.addWidget(cancel); jl.addLayout(job_actions)
        plans_widget = QWidget(); pl = QVBoxLayout(plans_widget); pl.addWidget(QLabel("Proposed edit plans"))
        self.plan_list = QListWidget(); self.plan_list.currentTextChanged.connect(self._show_plan); pl.addWidget(self.plan_list)
        self.plan_details = QLabel("Select a plan to inspect its source ranges, confidence and explanation."); self.plan_details.setWordWrap(True); pl.addWidget(self.plan_details)
        actions = QHBoxLayout(); approve = QPushButton("Approve plan"); approve.clicked.connect(self.approve_selected); reject = QPushButton("Reject plan"); reject.clicked.connect(self.reject_selected); apply = QPushButton("Apply to timeline"); apply.clicked.connect(self.apply_selected); actions.addWidget(approve); actions.addWidget(reject); actions.addWidget(apply); pl.addLayout(actions)
        split.addWidget(jobs_widget); split.addWidget(plans_widget); root.addWidget(split)
        self.status = QLabel("No AI jobs running. Model downloads are never started automatically."); root.addWidget(self.status)
        self._timer = QTimer(self); self._timer.timeout.connect(self.refresh_jobs); self._timer.start(1000)
    def _show_job(self, row: int) -> None:
        snapshots = self.manager.list_jobs()
        if row < 0 or row >= len(snapshots): self.job_details.setText("Select a job to inspect its result."); return
        snap = snapshots[row]
        lines = [f"Job: {snap.name}", f"State: {snap.state.value}", f"Progress: {snap.progress:.0%}", f"Message: {snap.message}"]
        if snap.error: lines.append(f"Error: {snap.error}")
        result = snap.result
        if isinstance(result, list):
            lines.append(f"Results: {len(result)}")
            lines.extend(str(item) for item in result[:50])
        elif hasattr(result, "segments"):
            lines.append(f"Language: {result.language or 'unknown'}")
            for segment in result.segments[:50]: lines.append(f"{segment.start:.2f}s–{segment.end:.2f}s  {segment.text}")
        elif result is not None: lines.append(str(result))
        self.job_details.setText("\\n".join(lines))

    def scan_scenes(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select video for scene analysis", "", "Video files (*.mp4 *.mov *.mkv *.avi *.webm);;All files (*)")
        if not path: return
        try:
            from ai.scene_detection.opencv_provider import OpenCVSceneProvider
            provider = OpenCVSceneProvider()
            job = self.manager.submit("Scene detection · " + Path(path).name, lambda ctx: (ctx.report(0.05, "Scanning video frames"), provider.detect(path))[1])
            self.status.setText(f"Scene analysis job queued: {job}")
        except Exception as exc: QMessageBox.warning(self, "Scene analysis unavailable", str(exc))

    def transcribe_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select audio/video for transcription", "", "Media files (*.wav *.mp3 *.m4a *.flac *.mp4 *.mov *.mkv);;All files (*)")
        if not path: return
        model_path = QFileDialog.getExistingDirectory(self, "Select an already-downloaded local Whisper model folder")
        if not model_path: return
        try:
            from ai.speech.whisper_provider import WhisperProvider
            provider = WhisperProvider(model_path)
            job = self.manager.submit("Transcription · " + path.rsplit("/", 1)[-1], lambda ctx: (ctx.report(0.05, "Transcribing locally"), provider.transcribe(path))[1])
            self.status.setText(f"Transcription job queued: {job}")
        except Exception as exc: QMessageBox.warning(self, "Transcription unavailable", str(exc))

    def add_plan(self, plan: EditPlan, known_asset_ids: set[str]) -> None:
        self.plans[plan.id] = plan; self.known_asset_ids = set(known_asset_ids)
        self.plan_list.addItem(plan.id); self.plan_list.setCurrentRow(self.plan_list.count() - 1)
    def _selected_plan(self) -> EditPlan | None:
        item = self.plan_list.currentItem()
        return self.plans.get(item.text()) if item else None
    def _show_plan(self, plan_id: str) -> None:
        plan = self.plans.get(plan_id)
        if not plan: self.plan_details.setText("Select a plan to review."); return
        lines = [f"Plan: {plan.id}", f"Status: {plan.state.value}", f"Model: {plan.model.name} · {plan.model.version}"]
        for i, item in enumerate(plan.suggestions, 1): lines.append(f"{i}. {item.operation}: {item.asset_id} {item.source_start:.2f}s–{item.source_end:.2f}s → frame {item.timeline_position}; confidence {item.confidence if item.confidence is not None else 'n/a'}; {item.explanation}")
        lines.extend(f"Warning: {warning}" for warning in plan.warnings)
        self.plan_details.setText("\n".join(lines))
    def approve_selected(self) -> None:
        plan = self._selected_plan()
        if not plan: return
        try: plan.approve(self.known_asset_ids); self._show_plan(plan.id); self.status.setText(f"Plan {plan.id} approved. Timeline application remains a separate explicit action.")
        except ValueError as exc: QMessageBox.warning(self, "Plan cannot be approved", str(exc))
    def apply_selected(self) -> None:
        plan = self._selected_plan()
        if not plan: return
        if self.apply_plan_callback is None: QMessageBox.information(self, "Timeline unavailable", "Open a project with the timeline workspace before applying this plan."); return
        try:
            applied = self.apply_plan_callback(plan)
            self.status.setText(f"Applied {len(applied)} editable clip(s) to the timeline. Use Timeline Undo to reverse changes.")
        except Exception as exc: QMessageBox.warning(self, "Could not apply AI plan", str(exc))
    def reject_selected(self) -> None:
        plan = self._selected_plan()
        if not plan: return
        try: plan.reject(); self._show_plan(plan.id)
        except ValueError as exc: QMessageBox.warning(self, "Plan cannot be rejected", str(exc))
    def refresh_jobs(self) -> None:
        snapshots = self.manager.list_jobs(); self.jobs.clear()
        for snap in snapshots:
            summary = f"{snap.name} · {snap.state.value} · {snap.progress:.0%} · {snap.message}"
            if snap.state is JobState.FAILED and snap.error: summary += f" · {snap.error}"
            self.jobs.addItem(summary)
        active = sum(s.state in {JobState.QUEUED, JobState.RUNNING, JobState.CANCELLING} for s in snapshots)\n        if snapshots: self._show_job(self.jobs.currentRow() if self.jobs.currentRow() >= 0 else len(snapshots) - 1)
        self.status.setText(f"{active} active job(s) · {len(snapshots)} job(s) in this session")
    def cancel_selected(self) -> None:
        row = self.jobs.currentRow(); snapshots = self.manager.list_jobs()
        if 0 <= row < len(snapshots):
            try: self.manager.cancel(snapshots[row].id)
            except KeyError: pass
            self.refresh_jobs()
    def shutdown(self) -> None:
        self._timer.stop(); self.manager.shutdown(wait=False)

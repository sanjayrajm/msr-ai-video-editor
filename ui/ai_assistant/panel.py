"""Desktop AI job monitor and explicit edit-plan review panel."""
from __future__ import annotations
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget
from ai.models import JobState
from ai.edit_plans.plans import EditPlan, PlanState
from ai.orchestrator.manager import AIJobManager

class AIAssistantPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = AIJobManager(); self.plans: dict[str, EditPlan] = {}; self.known_asset_ids: set[str] = set()
        root = QVBoxLayout(self)
        root.addWidget(QLabel("<h2>AI Assistant</h2><p>Local-first analysis · review every proposed edit before approval</p>"))
        split = QSplitter(); jobs_widget = QWidget(); jl = QVBoxLayout(jobs_widget); jl.addWidget(QLabel("Analysis jobs"))
        self.jobs = QListWidget(); jl.addWidget(self.jobs); job_actions = QHBoxLayout()
        refresh = QPushButton("Refresh jobs"); refresh.clicked.connect(self.refresh_jobs); job_actions.addWidget(refresh)
        cancel = QPushButton("Cancel selected"); cancel.clicked.connect(self.cancel_selected); job_actions.addWidget(cancel); jl.addLayout(job_actions)
        plans_widget = QWidget(); pl = QVBoxLayout(plans_widget); pl.addWidget(QLabel("Proposed edit plans"))
        self.plan_list = QListWidget(); self.plan_list.currentTextChanged.connect(self._show_plan); pl.addWidget(self.plan_list)
        self.plan_details = QLabel("Select a plan to inspect its source ranges, confidence and explanation."); self.plan_details.setWordWrap(True); pl.addWidget(self.plan_details)
        actions = QHBoxLayout(); approve = QPushButton("Approve plan"); approve.clicked.connect(self.approve_selected); reject = QPushButton("Reject plan"); reject.clicked.connect(self.reject_selected); actions.addWidget(approve); actions.addWidget(reject); pl.addLayout(actions)
        split.addWidget(jobs_widget); split.addWidget(plans_widget); root.addWidget(split)
        self.status = QLabel("No AI jobs running. Model downloads are never started automatically."); root.addWidget(self.status)
        self._timer = QTimer(self); self._timer.timeout.connect(self.refresh_jobs); self._timer.start(1000)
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
    def reject_selected(self) -> None:
        plan = self._selected_plan()
        if not plan: return
        try: plan.reject(); self._show_plan(plan.id)
        except ValueError as exc: QMessageBox.warning(self, "Plan cannot be rejected", str(exc))
    def refresh_jobs(self) -> None:
        snapshots = self.manager.list_jobs(); self.jobs.clear()
        for snap in snapshots: self.jobs.addItem(f"{snap.name} · {snap.state.value} · {snap.progress:.0%} · {snap.message}")
        active = sum(s.state in {JobState.QUEUED, JobState.RUNNING, JobState.CANCELLING} for s in snapshots)
        self.status.setText(f"{active} active job(s) · {len(snapshots)} job(s) in this session")
    def cancel_selected(self) -> None:
        row = self.jobs.currentRow(); snapshots = self.manager.list_jobs()
        if 0 <= row < len(snapshots):
            try: self.manager.cancel(snapshots[row].id)
            except KeyError: pass
            self.refresh_jobs()
    def shutdown(self) -> None:
        self._timer.stop(); self.manager.shutdown(wait=False)

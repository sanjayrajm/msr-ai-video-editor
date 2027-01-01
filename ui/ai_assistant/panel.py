"""Desktop AI job monitor and explicit edit-plan review panel."""
from __future__ import annotations
import json
from pathlib import Path
from PySide6.QtCore import QTimer, QStandardPaths
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget, QInputDialog, QComboBox, QLineEdit
from ai.models import JobState, ModelInfo
from ai.providers.registry import ModelRegistry
from ai.edit_plans.plans import EditPlan
from ai.orchestrator.manager import AIJobManager
from ai.history.store import AIHistoryStore

class AIAssistantPanel(QWidget):
    def __init__(self, parent=None, apply_plan_callback=None, asset_provider=None, sequence_provider=None):
        super().__init__(parent)
        self.apply_plan_callback = apply_plan_callback; self.asset_provider = asset_provider; self.sequence_provider = sequence_provider; self.manager = AIJobManager(); self.plans: dict[str, EditPlan] = {}; self.known_asset_ids: set[str] = set(); self.model_registry = ModelRegistry(); self.selected_whisper_model_path: str | None = None
        history_root = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
        self.history = AIHistoryStore(history_root / "ai-history.sqlite3")
        root = QVBoxLayout(self)
        root.addWidget(QLabel("<h2>AI Assistant</h2><p>Local-first analysis · review every proposed edit before approval</p>"))
        split = QSplitter(); jobs_widget = QWidget(); jl = QVBoxLayout(jobs_widget); jl.addWidget(QLabel("Analysis jobs"))
        self.jobs = QListWidget(); self.jobs.currentRowChanged.connect(self._show_job); jl.addWidget(self.jobs); self.job_details = QLabel("Select a job to inspect its result."); self.job_details.setWordWrap(True); jl.addWidget(self.job_details); job_actions = QHBoxLayout()
        scene = QPushButton("Scan scenes"); scene.clicked.connect(self.scan_scenes); job_actions.addWidget(scene)
        speech = QPushButton("Transcribe audio"); speech.clicked.connect(self.transcribe_audio); job_actions.addWidget(speech)
        build_plan = QPushButton("Build scene plan"); build_plan.clicked.connect(self.build_scene_plan); job_actions.addWidget(build_plan)
        model = QPushButton("Select local Whisper model"); model.clicked.connect(self.select_whisper_model); job_actions.addWidget(model)
        self.model_status = QLabel("Whisper model: not selected"); jl.addWidget(self.model_status)
        jl.addWidget(QLabel("Registered AI models"))
        self.model_provider_filter = QComboBox()
        self.model_provider_filter.addItem("All providers")
        self.model_provider_filter.currentTextChanged.connect(self.refresh_model_catalog)
        jl.addWidget(self.model_provider_filter)
        self.model_catalog = QListWidget()
        self.model_catalog.currentRowChanged.connect(self._show_model_details)
        jl.addWidget(self.model_catalog)
        self.model_details = QLabel("Select a registered model to inspect its metadata.")
        self.model_details.setWordWrap(True)
        jl.addWidget(self.model_details)
        remove_model = QPushButton("Remove selected model")
        remove_model.clicked.connect(self.remove_selected_model)
        jl.addWidget(remove_model)
        self.ollama_model = QComboBox()
        self.ollama_model.setObjectName("ollamaModelSelector")
        jl.addWidget(QLabel("Local Ollama model"))
        jl.addWidget(self.ollama_model)
        discover_ollama = QPushButton("Discover installed Ollama models")
        discover_ollama.clicked.connect(self.discover_ollama_models)
        jl.addWidget(discover_ollama)
        self.analysis_summary = QLineEdit()
        self.analysis_summary.setPlaceholderText("Analysis summary (scene cuts, transcript notes, highlights)")
        jl.addWidget(self.analysis_summary)
        use_analysis = QPushButton("Use latest scene + transcript analysis")
        use_analysis.setObjectName("useLatestAnalysisButton")
        use_analysis.clicked.connect(self.use_latest_analysis)
        jl.addWidget(use_analysis)
        self.editing_goal = QLineEdit()
        self.editing_goal.setPlaceholderText("Editing goal (e.g. create a 60-second energetic promo)")
        jl.addWidget(self.editing_goal)
        self.generate_ollama_plan_button = QPushButton("Generate AI edit plan")
        self.generate_ollama_plan_button.clicked.connect(self.generate_ollama_plan)
        jl.addWidget(self.generate_ollama_plan_button)
        self.model_config_path = history_root / "whisper-model.json"
        self._restore_whisper_model()
        self.refresh_model_catalog()
        refresh = QPushButton("Refresh jobs"); refresh.clicked.connect(self.refresh_jobs); job_actions.addWidget(refresh)
        cancel = QPushButton("Cancel selected"); cancel.clicked.connect(self.cancel_selected); job_actions.addWidget(cancel); jl.addLayout(job_actions)
        plans_widget = QWidget(); pl = QVBoxLayout(plans_widget); pl.addWidget(QLabel("Proposed edit plans"))
        self.plan_list = QListWidget(); self.plan_list.currentTextChanged.connect(self._show_plan); pl.addWidget(self.plan_list)
        for saved_plan in self.history.list_plans():
            self.plans[saved_plan.id] = saved_plan
            self.plan_list.addItem(saved_plan.id)
        self.plan_details = QLabel("Select a plan to inspect its source ranges, confidence and explanation."); self.plan_details.setWordWrap(True); pl.addWidget(self.plan_details)
        actions = QHBoxLayout(); approve = QPushButton("Approve plan"); approve.clicked.connect(self.approve_selected); reject = QPushButton("Reject plan"); reject.clicked.connect(self.reject_selected); apply = QPushButton("Apply to timeline"); apply.clicked.connect(self.apply_selected); actions.addWidget(approve); actions.addWidget(reject); actions.addWidget(apply); pl.addLayout(actions)
        split.addWidget(jobs_widget); split.addWidget(plans_widget); root.addWidget(split)
        self.status = QLabel("No AI jobs running. Model downloads are never started automatically."); root.addWidget(self.status)
        self._timer = QTimer(self); self._timer.timeout.connect(self.refresh_jobs); self._timer.start(1000)
    def _show_job(self, row: int) -> None:
        entries = getattr(self, "_job_entries", [])
        if row < 0 or row >= len(entries):
            self.job_details.setText("Select a job to inspect its result.")
            return
        entry = entries[row]
        snap = entry.get("snapshot")
        if snap is None:
            lines = [
                f"Job: {entry['name']}",
                f"State: {entry['state']}",
                f"Progress: {entry['progress']:.0%}",
                f"Message: {entry['message']}",
                f"Attempt: {entry['attempt']}",
                "History only: runtime results were not persisted, so this job cannot be resumed from this record.",
            ]
            if entry.get("error"):
                lines.append(f"Error: {entry['error']}")
            self.job_details.setText("\n".join(lines))
            return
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
        self.job_details.setText("\n".join(lines))

    def scan_scenes(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select video for scene analysis", "", "Video files (*.mp4 *.mov *.mkv *.avi *.webm);;All files (*)")
        if not path: return
        try:
            from ai.scene_detection.opencv_provider import OpenCVSceneProvider
            provider = OpenCVSceneProvider()
            job = self.manager.submit("Scene detection · " + Path(path).name, lambda ctx: (ctx.report(0.05, "Scanning video frames"), provider.detect(path))[1])
            self.status.setText(f"Scene analysis job queued: {job}")
        except Exception as exc: QMessageBox.warning(self, "Scene analysis unavailable", str(exc))

    def build_scene_plan(self) -> None:
        from uuid import uuid4
        from ai.models import ModelInfo, TimeRange
        from ai.highlights.scoring import HighlightCandidate
        from ai.edit_plans.rules import highlight_edit_plan
        snapshots = self.manager.list_jobs(); row = self.jobs.currentRow()
        if row < 0 or row >= len(snapshots): QMessageBox.information(self, "Select a scene scan", "Select a completed scene-detection job first."); return
        snap = snapshots[row]
        if snap.state is not JobState.SUCCEEDED or not isinstance(snap.result, list) or not snap.result:
            QMessageBox.information(self, "No scene boundaries", "Select a completed scene scan that found at least one scene boundary."); return
        assets = self.asset_provider() if self.asset_provider else []
        if not assets: QMessageBox.information(self, "No project media", "Open a project and import the source video into its media bin first."); return
        basename = snap.name.split(" · ", 1)[-1]
        matches = [asset for asset in assets if Path(asset.original_path).name == basename]
        choices = matches or assets
        labels = [f"{Path(asset.original_path).name} · {asset.id}" for asset in choices]
        selected, ok = QInputDialog.getItem(self, "Choose source asset", "Match the scene scan to an imported media asset:", labels, 0, False)
        if not ok: return
        asset = choices[labels.index(selected)]
        duration = float(asset.metadata.duration or 0)
        if duration <= 0: QMessageBox.warning(self, "Unknown duration", "The selected asset has no usable duration metadata."); return
        boundaries = sorted((item for item in snap.result if 0 < item.timestamp < duration), key=lambda item: item.timestamp)
        points = [0.0] + [item.timestamp for item in boundaries] + [duration]
        candidates = []
        for index, (start, end) in enumerate(zip(points, points[1:])):
            if end - start < 0.25: continue
            score = boundaries[index - 1].score if index > 0 and index - 1 < len(boundaries) else 0.5
            candidates.append(HighlightCandidate(TimeRange(start, end), max(0.0, min(1.0, score)), (f"scene-cut-confidence={score:.2f}",)))
        sequence = self.sequence_provider() if self.sequence_provider else None
        fps_num = sequence.fps_num if sequence else 30
        fps_den = sequence.fps_den if sequence else 1
        model = ModelInfo("opencv-hsv-scene", "OpenCV scene heuristic", "local", "OpenCV", "Apache-2.0", ("cpu",), True, "Scene-boundary heuristic only; not semantic highlight understanding")
        plan = highlight_edit_plan(str(uuid4()), asset.id, candidates, fps_num, fps_den, model, min_score=0.0)
        plan.warnings.append("Scene-only draft: inspect every range; scene cuts do not establish semantic importance.")
        self.add_plan(plan, {item.id for item in assets})
        self.status.setText(f"Created reviewable scene-based plan with {len(plan.suggestions)} suggestion(s). Nothing was edited yet.")

    def _restore_whisper_model(self) -> None:
        """Restore a previously selected local model only while its folder exists."""
        try:
            saved = json.loads(self.model_config_path.read_text(encoding="utf-8"))
            saved_path = saved.get("path", "")
            if not isinstance(saved_path, str) or not saved_path.strip():
                return
            model_path = Path(saved_path).expanduser().resolve()
            if not model_path.is_dir():
                return
            model = ModelInfo(
                id=f"whisper-local:{model_path}",
                name=model_path.name or "Local Whisper model",
                version="user-installed",
                provider="Whisper",
                license="User-supplied; verify the model license",
                hardware=("cpu",),
                local=True,
                notes=str(model_path),
            )
            self.model_registry.register(model)
            self.selected_whisper_model_path = str(model_path)
            self.model_status.setText(f"Whisper model: {model.name} · local · {model.license}")
            if hasattr(self, "model_catalog"):
                self.refresh_model_catalog()
        except (OSError, ValueError, TypeError, AttributeError):
            # A missing, malformed, or unreadable preference must not block the UI.
            return

    def refresh_model_catalog(self) -> None:
        """Refresh the visible catalog without discovering or downloading models."""
        providers = self.model_registry.list_providers()
        current = self.model_provider_filter.currentText()
        self.model_provider_filter.blockSignals(True)
        self.model_provider_filter.clear()
        self.model_provider_filter.addItem("All providers")
        self.model_provider_filter.addItems(providers)
        index = self.model_provider_filter.findText(current)
        self.model_provider_filter.setCurrentIndex(index if index >= 0 else 0)
        self.model_provider_filter.blockSignals(False)
        provider = self.model_provider_filter.currentText()
        models = self.model_registry.list_models(provider=None if provider == "All providers" else provider)
        self.model_catalog.clear()
        for model in models:
            mode = "Local" if model.local else "Remote"
            self.model_catalog.addItem(f"{model.name} · {model.provider} · {mode}")
        self.model_details.setText("Select a registered model to inspect its metadata." if models else "No models registered. Register an existing local model to begin.")

    def _show_model_details(self, row: int) -> None:
        provider = self.model_provider_filter.currentText()
        models = self.model_registry.list_models(provider=None if provider == "All providers" else provider)
        if row < 0 or row >= len(models):
            self.model_details.setText("Select a registered model to inspect its metadata.")
            return
        model = models[row]
        self.model_details.setText("\n".join((
            f"Name: {model.name}", f"Provider: {model.provider}",
            f"Version: {model.version}", f"Mode: {'Local' if model.local else 'Remote'}",
            f"License: {model.license}", f"Hardware: {', '.join(model.hardware) or 'Not specified'}",
            f"Notes: {model.notes or 'None'}",
        )))

    def remove_selected_model(self) -> None:
        row = self.model_catalog.currentRow()
        provider = self.model_provider_filter.currentText()
        models = self.model_registry.list_models(provider=None if provider == "All providers" else provider)
        if row < 0 or row >= len(models):
            QMessageBox.information(self, "Select a model", "Select a registered model to remove.")
            return
        model = models[row]
        if model.id == f"whisper-local:{self.selected_whisper_model_path}":
            self.selected_whisper_model_path = None
            try:
                self.model_config_path.unlink(missing_ok=True)
            except OSError as exc:
                QMessageBox.warning(self, "Could not clear model preference", str(exc))
                return
            self.model_status.setText("Whisper model: not selected")
        self.model_registry.unregister(model.id)
        self.refresh_model_catalog()
        self.status.setText(f"Removed {model.name} from the registered model catalog. Model files were not deleted.")

    def discover_ollama_models(self) -> None:
        """Discover already-installed local models; never start or download Ollama."""
        try:
            from ai.providers.ollama_catalog import OllamaCatalog
            models = OllamaCatalog().register_available(self.model_registry)
            self.refresh_model_catalog()
            self.refresh_ollama_model_choices()
            self.status.setText(
                f"Discovered {len(models)} installed local Ollama model(s). "
                "Verify model licenses; no downloads were started."
            )
        except Exception as exc:
            self.status.setText(f"Local Ollama discovery failed: {exc}")

    def refresh_ollama_model_choices(self) -> None:
        selected = self.ollama_model.currentData()
        self.ollama_model.clear()
        for model in self.model_registry.list_models(local_only=True, provider="Ollama"):
            self.ollama_model.addItem(f"{model.name} · {model.version}", model.id)
        index = self.ollama_model.findData(selected)
        if index >= 0:
            self.ollama_model.setCurrentIndex(index)

    def use_latest_analysis(self) -> None:
        """Build an asset-aware planning summary from the latest successful analysis jobs."""
        snapshots = self.manager.list_jobs()
        assets = self.asset_provider() if self.asset_provider else []
        assets_by_id = {str(asset.id): asset for asset in assets}
        assets_by_name = {
            Path(asset.original_path).name.casefold(): asset
            for asset in assets if getattr(asset, "original_path", None)
        }
        latest_scenes = next((
            snap for snap in reversed(snapshots)
            if snap.state is JobState.SUCCEEDED
            and isinstance(snap.result, list)
            and all(hasattr(item, "timestamp") and hasattr(item, "score") for item in snap.result)
        ), None)
        latest_transcript = next((
            snap for snap in reversed(snapshots)
            if snap.state is JobState.SUCCEEDED
            and hasattr(snap.result, "segments")
            and hasattr(snap.result, "asset_id")
        ), None)
        sections = []
        if latest_scenes is not None:
            source_name = str(getattr(latest_scenes, "name", "")).split(" · ", 1)[-1]
            asset = assets_by_name.get(Path(source_name).name.casefold()) if source_name else None
            if assets and asset is None:
                source_label = Path(source_name).name if source_name else "unknown source"
                sections.append(
                    f"Scene detection result for {source_label} was skipped because "
                    "it could not be matched to current project media."
                )
            else:
                boundaries = sorted(latest_scenes.result, key=lambda item: item.timestamp)
                scene_text = ", ".join(
                    f"{item.timestamp:.2f}s (confidence {item.score:.2f})"
                    for item in boundaries[:40]
                ) or "No scene boundaries detected"
                asset_label = f"asset_id={asset.id}; " if asset is not None else ""
                sections.append(
                    f"Scene detection: {asset_label}{len(boundaries)} cut(s). "
                    f"Boundaries: {scene_text}."
                )
        if latest_transcript is not None:
            transcript = latest_transcript.result
            asset = assets_by_id.get(str(transcript.asset_id))
            if assets and asset is None:
                sections.append(
                    f"Transcription result for an asset no longer in the project "
                    f"({transcript.asset_id}) was skipped."
                )
            else:
                segments = list(transcript.segments)
                excerpts = [
                    f"{segment.start:.2f}-{segment.end:.2f}s: {' '.join(segment.text.split())[:240]}"
                    for segment in segments[:12]
                ]
                language = transcript.language or "unknown"
                asset_label = f"asset_id={transcript.asset_id}; "
                sections.append(
                    f"Transcription: {asset_label}language={language}; {len(segments)} segment(s). "
                    + ("Transcript excerpts: " + " | ".join(excerpts) if excerpts else "No speech segments.")
                )
        if not sections:
            self.status.setText(
                "No completed scene-detection or transcription results are available "
                "for the current project. Run analysis again or check the imported media."
            )
            return
        self.analysis_summary.setText(" ".join(sections)[:4000])
        self.status.setText(
            "Loaded asset-aware scene/transcription analysis into the planning summary. "
            "Results are matched to current project media; media paths and bytes are excluded."
        )

    def generate_ollama_plan(self) -> None:
        """Queue local metadata-only planning on the background AI worker."""
        model_id = self.ollama_model.currentData()
        goal = self.editing_goal.text().strip()
        summary = self.analysis_summary.text().strip()
        if not model_id:
            QMessageBox.information(self, "Discover an Ollama model",
                "Discover an already-installed local Ollama model and select it first.")
            return
        if not goal or not summary:
            QMessageBox.information(self, "Add planning context",
                "Enter both an analysis summary and an editing goal.")
            return
        assets = self.asset_provider() if self.asset_provider else []
        durations = {
            item.id: float(item.metadata.duration or 0)
            for item in assets if float(item.metadata.duration or 0) > 0
        }
        if not durations:
            QMessageBox.information(self, "No usable project media",
                "Open a project and import media with known duration metadata first.")
            return
        try:
            model = self.model_registry.select(model_id, local_only=True)
            from ai.providers.ollama_edit_planner import OllamaEditPlanner
            planner = OllamaEditPlanner(model)
            known_ids = set(durations)
            def task(ctx):
                ctx.report(0.05, "Preparing local analysis metadata")
                plan = planner.create_plan(assets=durations,
                    analysis_summary=summary, editing_goal=goal)
                ctx.report(0.95, "Validating proposed edit plan")
                return plan
            job_id = self.manager.submit("Ollama edit planning · " + model.name, task)
            self._ollama_job_assets = getattr(self, "_ollama_job_assets", {})
            self._ollama_job_assets[job_id] = known_ids
            self.generate_ollama_plan_button.setEnabled(False)
            self._ollama_status = (
                f"Queued local Ollama planning job {job_id}. Only asset IDs, durations "
                "and the supplied summary/goal are sent to localhost."
            )
            self.status.setText(self._ollama_status)
        except Exception as exc:
            self.status.setText(f"Could not queue Ollama planning: {exc}")

    def select_whisper_model(self) -> None:
        model_path = QFileDialog.getExistingDirectory(self, "Select an already-downloaded local Whisper model folder")
        if not model_path:
            return
        path = Path(model_path)
        model = ModelInfo(
            id=f"whisper-local:{path.resolve()}",
            name=path.name or "Local Whisper model",
            version="user-installed",
            provider="Whisper",
            license="User-supplied; verify the model license",
            hardware=("cpu",),
            local=True,
            notes=str(path.resolve()),
        )
        self.model_registry.register(model)
        self.selected_whisper_model_path = str(path.resolve())
        self.model_config_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_config = self.model_config_path.with_suffix(".tmp")
        temporary_config.write_text(
            json.dumps({"path": self.selected_whisper_model_path}, indent=2),
            encoding="utf-8",
        )
        temporary_config.replace(self.model_config_path)
        self.model_status.setText(f"Whisper model: {model.name} · local · {model.license}")
        self.refresh_model_catalog()
        self.status.setText("Selected an existing local Whisper model. No model was downloaded.")

    def transcribe_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select audio/video for transcription", "", "Media files (*.wav *.mp3 *.m4a *.flac *.mp4 *.mov *.mkv);;All files (*)")
        if not path: return
        model_path = self.selected_whisper_model_path
        if not model_path:
            QMessageBox.information(self, "Select a local model", "Choose an already-downloaded local Whisper model before starting transcription.")
            return
        try:
            model = next((item for item in self.model_registry.list_models(local_only=True, provider="Whisper") if item.notes == model_path), None)
            if model is None:
                raise ValueError("The selected local Whisper model is no longer registered. Select it again.")
            self.model_registry.select(model.id, local_only=True, available_hardware={"cpu"})
            from ai.speech.whisper_provider import WhisperProvider
            provider = WhisperProvider(model_path)
            job = self.manager.submit("Transcription · " + Path(path).name, lambda ctx: (ctx.report(0.05, "Transcribing locally"), provider.transcribe(path))[1])
            self.status.setText(f"Transcription job queued: {job}")
        except Exception as exc: QMessageBox.warning(self, "Transcription unavailable", str(exc))

    def add_plan(self, plan: EditPlan, known_asset_ids: set[str]) -> None:
        self.plans[plan.id] = plan; self.known_asset_ids = set(known_asset_ids)
        self.history.save_plan(plan)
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
        try:
            assets = self.asset_provider() if self.asset_provider else []
            durations = {
                item.id: float(item.metadata.duration or 0)
                for item in assets if float(item.metadata.duration or 0) > 0
            }
            known_ids = set(self.known_asset_ids) | set(durations)
            plan.approve(known_ids, durations or None)
            self.known_asset_ids = known_ids
            self.history.save_plan(plan)
            self._show_plan(plan.id)
            self.status.setText(
                f"Plan {plan.id} approved. Timeline application remains a separate explicit action."
            )
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Plan cannot be approved", str(exc))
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
        try: plan.reject(); self.history.save_plan(plan); self._show_plan(plan.id)
        except ValueError as exc: QMessageBox.warning(self, "Plan cannot be rejected", str(exc))
    def refresh_jobs(self) -> None:
        selected_row = self.jobs.currentRow()
        snapshots = self.manager.list_jobs()
        for snapshot in snapshots:
            self.history.save_job(snapshot)
        for snapshot in snapshots:
            result = snapshot.result
            if isinstance(result, EditPlan) and result.id not in self.plans:
                known = getattr(self, "_ollama_job_assets", {}).get(snapshot.id, set())
                if known:
                    self.add_plan(result, known)
                    self._ollama_status = (
                        f"Generated proposed plan {result.id} with {len(result.suggestions)} suggestion(s). "
                        "Review and approve it explicitly; no timeline edits were applied."
                    )
            if snapshot.state in {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED}:
                if snapshot.id in getattr(self, "_ollama_job_assets", {}):
                    self.generate_ollama_plan_button.setEnabled(True)
                    if snapshot.state is JobState.FAILED:
                        self._ollama_status = f"Ollama planning failed: {snapshot.error or 'Unknown error'}"
                    elif snapshot.state is JobState.CANCELLED:
                        self._ollama_status = "Ollama planning was cancelled."
        live_ids = {snapshot.id for snapshot in snapshots}
        historical = [item for item in self.history.list_jobs() if item["id"] not in live_ids]
        self._job_entries = [{"snapshot": snapshot} for snapshot in snapshots]
        self._job_entries.extend(historical)
        self.jobs.clear()
        for entry in self._job_entries:
            snap = entry.get("snapshot")
            if snap is not None:
                summary = f"{snap.name} · {snap.state.value} · {snap.progress:.0%} · {snap.message}"
                if snap.state is JobState.FAILED and snap.error: summary += f" · {snap.error}"
            else:
                summary = f"{entry['name']} · {entry['state']} · {entry['progress']:.0%} · {entry['message']} · history"
                if entry.get("error"): summary += f" · {entry['error']}"
            self.jobs.addItem(summary)
        active = sum(
            entry["snapshot"].state in {JobState.QUEUED, JobState.RUNNING, JobState.CANCELLING}
            for entry in self._job_entries if entry.get("snapshot") is not None
        )
        if self._job_entries:
            row = selected_row if 0 <= selected_row < len(self._job_entries) else 0
            self.jobs.setCurrentRow(row)
            self._show_job(row)
        else:
            self.job_details.setText("No current or historical AI jobs.")
        summary = (
            f"{active} active job(s) · {len(snapshots)} session job(s) · "
            f"{len(historical)} historical job(s)"
        )
        ollama_status = getattr(self, "_ollama_status", "")
        self.status.setText(f"{summary} · {ollama_status}" if ollama_status else summary)
    def cancel_selected(self) -> None:
        row = self.jobs.currentRow()
        entries = getattr(self, "_job_entries", [])
        if 0 <= row < len(entries) and entries[row].get("snapshot") is not None:
            snap = entries[row]["snapshot"]
            if snap.state in {JobState.QUEUED, JobState.RUNNING}:
                try: self.manager.cancel(snap.id)
                except KeyError: pass
                self.refresh_jobs()
    def shutdown(self) -> None:
        self._timer.stop(); self.manager.shutdown(wait=False)

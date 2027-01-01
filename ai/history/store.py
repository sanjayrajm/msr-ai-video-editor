"""SQLite-backed local history for AI jobs and reviewable edit plans.

Only job metadata is persisted: arbitrary inference results may contain large or
non-serializable objects. Edit plans are stored in full and can be restored.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from ai.models import JobSnapshot, JobState, ModelInfo
from ai.edit_plans.plans import EditPlan, EditSuggestion, PlanState


class AIHistoryStore:
    """Small, project-independent SQLite store for AI activity and plan history."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS ai_jobs (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, state TEXT NOT NULL,
                    progress REAL NOT NULL, message TEXT NOT NULL, attempt INTEGER NOT NULL,
                    error TEXT, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS ai_edit_plans (
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def save_job(self, snapshot: JobSnapshot) -> None:
        if not 0.0 <= snapshot.progress <= 1.0:
            raise ValueError("Job progress must be between 0 and 1")
        with self._connect() as db:
            db.execute(
                """INSERT INTO ai_jobs(id,name,state,progress,message,attempt,error)
                   VALUES(?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET name=excluded.name,state=excluded.state,
                   progress=excluded.progress,message=excluded.message,
                   attempt=excluded.attempt,error=excluded.error,updated_at=CURRENT_TIMESTAMP""",
                (snapshot.id, snapshot.name, snapshot.state.value, snapshot.progress,
                 snapshot.message, snapshot.attempt, snapshot.error),
            )

    def list_jobs(self, limit: int = 100) -> list[dict[str, Any]]:
        if limit < 1:
            raise ValueError("Limit must be positive")
        with self._connect() as db:
            rows = db.execute(
                "SELECT id,name,state,progress,message,attempt,error,updated_at "
                "FROM ai_jobs ORDER BY updated_at DESC,id LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def save_plan(self, plan: EditPlan) -> None:
        payload = {
            "id": plan.id,
            "state": plan.state.value,
            "model": {
                "id": plan.model.id, "name": plan.model.name,
                "version": plan.model.version, "provider": plan.model.provider,
                "license": plan.model.license, "hardware": list(plan.model.hardware),
                "local": plan.model.local, "notes": plan.model.notes,
            },
            "warnings": list(plan.warnings),
            "suggestions": [
                {
                    "asset_id": item.asset_id, "source_start": item.source_start,
                    "source_end": item.source_end, "timeline_position": item.timeline_position,
                    "operation": item.operation, "explanation": item.explanation,
                    "confidence": item.confidence, "warnings": list(item.warnings),
                }
                for item in plan.suggestions
            ],
        }
        encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False)
        with self._connect() as db:
            db.execute(
                """INSERT INTO ai_edit_plans(id,payload) VALUES(?,?)
                   ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,
                   updated_at=CURRENT_TIMESTAMP""", (plan.id, encoded)
            )

    def list_plans(self) -> list[EditPlan]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT payload FROM ai_edit_plans ORDER BY updated_at DESC,id"
            ).fetchall()
        plans = []
        for row in rows:
            data = json.loads(row["payload"])
            model_data = data["model"]
            model = ModelInfo(
                model_data["id"], model_data["name"], model_data["version"],
                model_data["provider"], model_data["license"],
                tuple(model_data["hardware"]), bool(model_data["local"]), model_data["notes"],
            )
            suggestions = [
                EditSuggestion(
                    item["asset_id"], item["source_start"], item["source_end"],
                    item["timeline_position"], item["operation"], item["explanation"],
                    item["confidence"], tuple(item["warnings"]),
                )
                for item in data["suggestions"]
            ]
            plans.append(EditPlan(
                data["id"], suggestions, model, PlanState(data["state"]), list(data["warnings"])
            ))
        return plans

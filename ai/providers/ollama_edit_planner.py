"""Optional local Ollama adapter for reviewable AI edit-plan proposals."""
from __future__ import annotations

import json
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from uuid import uuid4

from ai.edit_plans.plans import EditPlan, EditSuggestion
from ai.models import ModelInfo


class OllamaEditPlanner:
    """Ask a locally installed Ollama model for JSON edit suggestions.

    The adapter sends only the supplied analysis metadata, never media bytes or
    file paths. Suggestions are validated and remain proposed until reviewed.
    """

    def __init__(
        self,
        model: ModelInfo,
        base_url: str = "http://127.0.0.1:11434",
        timeout: float = 60.0,
    ):
        parsed = urlparse(base_url)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Ollama inference is restricted to a local HTTP endpoint")
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError("Ollama base URL must not contain a path, query, or fragment")
        if not model.local or model.provider.casefold() != "ollama" or not model.id.startswith("ollama:"):
            raise ValueError("A locally discovered Ollama model is required")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def create_plan(
        self,
        *,
        assets: dict[str, float],
        analysis_summary: str,
        editing_goal: str,
        plan_id: str | None = None,
    ) -> EditPlan:
        if not assets or any(not key or duration <= 0 for key, duration in assets.items()):
            raise ValueError("Assets must contain IDs with positive source durations")
        if not analysis_summary.strip() or not editing_goal.strip():
            raise ValueError("Analysis summary and editing goal are required")

        context = {
            "assets": [{"asset_id": key, "duration_seconds": duration}
                       for key, duration in sorted(assets.items())],
            "analysis_summary": analysis_summary,
            "editing_goal": editing_goal,
        }
        schema = {
            "type": "object",
            "properties": {
                "suggestions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "asset_id": {"type": "string"},
                            "source_start": {"type": "number"},
                            "source_end": {"type": "number"},
                            "timeline_position": {"type": "integer"},
                            "operation": {"type": "string", "enum": ["insert", "keep", "remove", "highlight"]},
                            "explanation": {"type": "string"},
                            "confidence": {"type": "number"},
                        },
                        "required": ["asset_id", "source_start", "source_end", "timeline_position",
                                     "operation", "explanation", "confidence"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["suggestions"],
            "additionalProperties": False,
        }
        payload = {
            "model": self.model.name,
            "stream": False,
            "format": schema,
            "messages": [
                {"role": "system", "content": (
                    "You are an editing assistant. Return only valid JSON matching the schema. "
                    "Suggest source ranges within the supplied assets. Never invent asset IDs. "
                    "Do not claim to have edited media. Keep explanations concise."
                )},
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ],
            "options": {"temperature": 0.2},
        }
        request = Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError, OSError) as exc:
            raise ConnectionError(f"Could not call local Ollama: {exc}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Ollama returned invalid response JSON") from exc

        message = result.get("message") if isinstance(result, dict) else None
        raw = message.get("content") if isinstance(message, dict) else None
        if not isinstance(raw, str):
            raise ValueError("Ollama response is missing message content")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("Ollama did not return valid edit-plan JSON") from exc
        if not isinstance(data, dict) or set(data) != {"suggestions"} or not isinstance(data["suggestions"], list):
            raise ValueError("Ollama edit-plan response has an invalid structure")

        suggestions = []
        for row in data["suggestions"]:
            expected = {"asset_id", "source_start", "source_end", "timeline_position",
                        "operation", "explanation", "confidence"}
            if not isinstance(row, dict) or set(row) != expected:
                raise ValueError("Ollama returned a suggestion with invalid fields")
            asset_id = row["asset_id"]
            if asset_id not in assets:
                raise ValueError(f"Ollama referenced unknown asset: {asset_id}")
            try:
                start, end = float(row["source_start"]), float(row["source_end"])
                position = row["timeline_position"]
                confidence = float(row["confidence"])
                if isinstance(position, bool) or not isinstance(position, int):
                    raise ValueError("Timeline position must be an integer")
                if end > assets[asset_id]:
                    raise ValueError(f"Ollama source range exceeds duration for {asset_id}")
                if not isinstance(row["explanation"], str):
                    raise ValueError("Suggestion explanation must be text")
                suggestions.append(EditSuggestion(
                    asset_id=asset_id,
                    source_start=start,
                    source_end=end,
                    timeline_position=position,
                    operation=row["operation"],
                    explanation=row["explanation"],
                    confidence=confidence,
                ))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid Ollama suggestion: {exc}") from exc

        return EditPlan(plan_id or f"ollama-plan-{uuid4().hex[:12]}", suggestions, self.model)

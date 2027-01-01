"""Tests for local Ollama edit-plan inference and validation."""
import json
from urllib.error import URLError

import pytest

from ai.models import ModelInfo
from ai.providers.ollama_edit_planner import OllamaEditPlanner


MODEL = ModelInfo(
    "ollama:llama3:latest", "llama3:latest", "digest123", "Ollama",
    "Verify model license", ("cpu",), True,
)


class FakeResponse:
    def __init__(self, content):
        self.body = json.dumps({"message": {"content": json.dumps(content)}}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


def suggestion(**overrides):
    row = {
        "asset_id": "clip-a",
        "source_start": 1.0,
        "source_end": 4.0,
        "timeline_position": 30,
        "operation": "highlight",
        "explanation": "Strong opening moment",
        "confidence": 0.88,
    }
    row.update(overrides)
    return row


def test_ollama_planner_returns_reviewable_plan_and_sends_only_analysis(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request, timeout, json.loads(request.data)))
        return FakeResponse({"suggestions": [suggestion()]})

    monkeypatch.setattr("ai.providers.ollama_edit_planner.urlopen", fake_urlopen)
    planner = OllamaEditPlanner(MODEL, timeout=9)
    plan = planner.create_plan(
        assets={"clip-a": 10.0},
        analysis_summary="Speech starts at 1 second; high-energy section at 3 seconds.",
        editing_goal="Create a concise introduction",
        plan_id="plan-test",
    )

    assert plan.id == "plan-test"
    assert plan.state.value == "proposed"
    assert len(plan.suggestions) == 1
    assert plan.suggestions[0].asset_id == "clip-a"
    request, timeout, payload = calls[0]
    assert request.full_url == "http://127.0.0.1:11434/api/chat"
    assert timeout == 9
    assert payload["model"] == "llama3:latest"
    assert "media_path" not in payload["messages"][1]["content"]
    assert payload["stream"] is False


@pytest.mark.parametrize("row", [
    suggestion(asset_id="missing"),
    suggestion(source_end=11.0),
    suggestion(source_start=-1.0),
    suggestion(operation="execute"),
    suggestion(confidence=1.5),
    suggestion(extra="not allowed"),
])
def test_ollama_planner_rejects_unsafe_or_invalid_suggestions(monkeypatch, row):
    monkeypatch.setattr(
        "ai.providers.ollama_edit_planner.urlopen",
        lambda *_args, **_kwargs: FakeResponse({"suggestions": [row]}),
    )
    with pytest.raises(ValueError):
        OllamaEditPlanner(MODEL).create_plan(
            assets={"clip-a": 10.0}, analysis_summary="Signals", editing_goal="Short edit"
        )


def test_ollama_planner_rejects_remote_models_and_non_local_endpoints():
    remote = ModelInfo("ollama:remote", "remote", "1", "Ollama", "Unknown", local=False)
    with pytest.raises(ValueError, match="locally discovered"):
        OllamaEditPlanner(remote)
    with pytest.raises(ValueError, match="local HTTP"):
        OllamaEditPlanner(MODEL, "http://192.168.1.4:11434")


def test_ollama_planner_reports_connection_and_bad_json(monkeypatch):
    def offline(*_args, **_kwargs):
        raise URLError("offline")

    monkeypatch.setattr("ai.providers.ollama_edit_planner.urlopen", offline)
    planner = OllamaEditPlanner(MODEL)
    with pytest.raises(ConnectionError, match="local Ollama"):
        planner.create_plan(
            assets={"clip-a": 10}, analysis_summary="Signals", editing_goal="Short edit"
        )

    class InvalidResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b"not json"

    monkeypatch.setattr(
        "ai.providers.ollama_edit_planner.urlopen",
        lambda *_args, **_kwargs: InvalidResponse(),
    )
    with pytest.raises(ValueError, match="invalid response JSON"):
        planner.create_plan(
            assets={"clip-a": 10}, analysis_summary="Signals", editing_goal="Short edit"
        )


def test_ollama_planner_rejects_missing_inputs():
    planner = OllamaEditPlanner(MODEL)
    with pytest.raises(ValueError, match="Assets"):
        planner.create_plan(assets={}, analysis_summary="x", editing_goal="y")
    with pytest.raises(ValueError, match="required"):
        planner.create_plan(assets={"clip-a": 10}, analysis_summary=" ", editing_goal="y")

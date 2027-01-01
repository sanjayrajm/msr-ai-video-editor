"""Tests for safe local Ollama catalog discovery."""
import io
import json
from urllib.error import URLError

import pytest

from ai.providers.ollama_catalog import OllamaCatalog
from ai.providers.registry import ModelRegistry


class FakeResponse:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


def test_ollama_discovery_lists_installed_models_without_downloading(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, timeout))
        return FakeResponse({
            "models": [
                {"name": "llama3:latest", "digest": "abcdef1234567890",
                 "details": {"family": "llama", "parameter_size": "8B",
                             "quantization_level": "Q4_K_M"}},
                {"name": "qwen2.5:7b", "digest": "1234567890abcdef"},
                {"invalid": "row"},
            ]
        })

    monkeypatch.setattr("ai.providers.ollama_catalog.urlopen", fake_urlopen)
    models = OllamaCatalog(timeout=1.5).discover()

    assert [model.name for model in models] == ["llama3:latest", "qwen2.5:7b"]
    assert all(model.local and model.provider == "Ollama" for model in models)
    assert "verify the model license" in models[0].license
    assert "8B" in models[0].notes
    assert calls == [("http://127.0.0.1:11434/api/tags", 1.5)]


def test_ollama_discovery_registers_only_discovered_models(monkeypatch):
    monkeypatch.setattr(
        "ai.providers.ollama_catalog.urlopen",
        lambda *_args, **_kwargs: FakeResponse({"models": [{"name": "mistral:latest"}]}),
    )
    registry = ModelRegistry()
    models = OllamaCatalog().register_available(registry)

    assert registry.get("ollama:mistral:latest") == models[0]
    assert registry.list_providers() == ["Ollama"]


@pytest.mark.parametrize("url", [
    "https://127.0.0.1:11434",
    "http://192.168.1.20:11434",
    "http://example.com:11434",
    "http://127.0.0.1:11434/api",
])
def test_ollama_catalog_rejects_non_local_or_ambiguous_endpoints(url):
    with pytest.raises(ValueError):
        OllamaCatalog(base_url=url)


def test_ollama_catalog_reports_connection_and_invalid_payload(monkeypatch):
    def offline(*_args, **_kwargs):
        raise URLError("offline")

    monkeypatch.setattr("ai.providers.ollama_catalog.urlopen", offline)
    with pytest.raises(ConnectionError, match="local Ollama"):
        OllamaCatalog().discover()

    monkeypatch.setattr(
        "ai.providers.ollama_catalog.urlopen",
        lambda *_args, **_kwargs: FakeResponse({"unexpected": []}),
    )
    with pytest.raises(ValueError, match="models list"):
        OllamaCatalog().discover()

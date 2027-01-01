"""Local Ollama model discovery; never downloads or starts models."""
from __future__ import annotations

import json
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from ai.models import ModelInfo
from ai.providers.registry import ModelRegistry


class OllamaCatalog:
    """Discover models already present in a local Ollama instance."""

    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout: float = 2.0):
        parsed = urlparse(base_url)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Ollama discovery is restricted to a local HTTP endpoint")
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError("Ollama base URL must not contain a path, query, or fragment")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def discover(self) -> list[ModelInfo]:
        """Return registered metadata for models already installed in Ollama."""
        request = Request(f"{self.base_url}/api/tags", headers={"Accept": "application/json"})
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError, OSError) as exc:
            raise ConnectionError(f"Could not reach local Ollama at {self.base_url}: {exc}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Ollama returned invalid model-catalog JSON") from exc

        rows = payload.get("models") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise ValueError("Ollama response is missing a models list")

        discovered: list[ModelInfo] = []
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("name"), str):
                continue
            name = row["name"].strip()
            if not name:
                continue
            details = row.get("details") if isinstance(row.get("details"), dict) else {}
            family = details.get("family") or "unknown"
            parameter_size = details.get("parameter_size") or "unknown size"
            quantization = details.get("quantization_level") or "unknown quantization"
            discovered.append(
                ModelInfo(
                    id=f"ollama:{name}",
                    name=name,
                    version=str(row.get("digest", "unknown"))[:12],
                    provider="Ollama",
                    license="Not reported by Ollama; verify the model license before use",
                    hardware=("cpu",),
                    local=True,
                    notes=f"Family: {family}; parameters: {parameter_size}; quantization: {quantization}",
                )
            )
        return sorted(discovered, key=lambda item: (item.name.casefold(), item.id))

    def register_available(self, registry: ModelRegistry) -> list[ModelInfo]:
        """Register discovered models without replacing unrelated provider entries."""
        models = self.discover()
        for model in models:
            registry.register(model)
        return models

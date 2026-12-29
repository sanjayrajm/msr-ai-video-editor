"""Atomic storage and asset-reference validation for template manifests."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile
from creative.assets.catalog import AssetCatalog
from creative.templates.models import TemplateManifest

_TEMPLATE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")


class TemplateStore:
    def __init__(self, directory: str | Path, asset_catalog: AssetCatalog | None = None) -> None:
        self.directory = Path(directory)
        self.asset_catalog = asset_catalog

    def _path(self, template_id: str) -> Path:
        if not _TEMPLATE_ID.fullmatch(template_id):
            raise ValueError("Invalid template id")
        return self.directory / f"{template_id}.json"

    def save(self, manifest: TemplateManifest) -> Path:
        if self.asset_catalog is not None:
            for asset_id in manifest.asset_ids:
                self.asset_catalog.get(asset_id)
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self._path(manifest.template_id)
        payload = json.dumps(manifest.to_dict(), indent=2, sort_keys=True) + "\n"
        fd, temporary_name = tempfile.mkstemp(prefix=f".{manifest.template_id}-", suffix=".tmp", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, path)
        except Exception:
            Path(temporary_name).unlink(missing_ok=True)
            raise
        return path

    def load(self, template_id: str) -> TemplateManifest:
        data = json.loads(self._path(template_id).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Template manifest must be an object")
        manifest = TemplateManifest.from_dict(data)
        if self.asset_catalog is not None:
            for asset_id in manifest.asset_ids:
                self.asset_catalog.get(asset_id)
        return manifest

    def list_ids(self) -> list[str]:
        if not self.directory.exists():
            return []
        return sorted(path.stem for path in self.directory.glob("*.json") if path.is_file())

"""Local asset catalog with provenance, license metadata and safe imports."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any, Mapping

_ASSET_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
_ALLOWED_RIGHTS = {"verified", "review_required"}


@dataclass(frozen=True)
class AssetRecord:
    asset_id: str
    name: str
    kind: str
    relative_path: str
    source: str
    author: str
    license_id: str
    license_url: str = ""
    attribution: str = ""
    allowed_uses: tuple[str, ...] = ("personal",)
    rights_status: str = "review_required"
    sha256: str = ""
    version: int = 1

    def __post_init__(self) -> None:
        if not _ASSET_ID.fullmatch(self.asset_id):
            raise ValueError("Invalid asset id")
        if not self.name.strip() or not self.kind.strip() or not self.source.strip():
            raise ValueError("Asset name, kind and source are required")
        if not self.license_id.strip():
            raise ValueError("License identifier is required; use creator-owned when applicable")
        if not self.allowed_uses or any(not item.strip() for item in self.allowed_uses):
            raise ValueError("At least one allowed use is required")
        if self.rights_status not in _ALLOWED_RIGHTS:
            raise ValueError("Unsupported rights status")
        if self.version != 1:
            raise ValueError("Unsupported asset record version")
        if self.sha256 and not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("Invalid SHA-256 digest")
        path = Path(self.relative_path)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Asset path must be relative and remain inside the catalog")

    @property
    def distribution_ready(self) -> bool:
        return self.rights_status == "verified"

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version, "asset_id": self.asset_id, "name": self.name,
            "kind": self.kind, "relative_path": self.relative_path, "source": self.source,
            "author": self.author, "license_id": self.license_id, "license_url": self.license_url,
            "attribution": self.attribution, "allowed_uses": list(self.allowed_uses),
            "rights_status": self.rights_status, "sha256": self.sha256,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AssetRecord":
        expected = {"version", "asset_id", "name", "kind", "relative_path", "source", "author",
                    "license_id", "license_url", "attribution", "allowed_uses", "rights_status", "sha256"}
        if set(data) != expected:
            raise ValueError("Invalid asset record fields")
        if not isinstance(data["allowed_uses"], list):
            raise ValueError("allowed_uses must be a list")
        return cls(
            asset_id=str(data["asset_id"]), name=str(data["name"]), kind=str(data["kind"]),
            relative_path=str(data["relative_path"]), source=str(data["source"]),
            author=str(data["author"]), license_id=str(data["license_id"]),
            license_url=str(data["license_url"]), attribution=str(data["attribution"]),
            allowed_uses=tuple(str(x) for x in data["allowed_uses"]),
            rights_status=str(data["rights_status"]), sha256=str(data["sha256"]),
            version=int(data["version"]),
        )


class AssetCatalog:
    """Copy user-selected files into a managed catalog and persist their provenance."""

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory).expanduser().resolve()
        self.files_dir = self.directory / "files"
        self.records_dir = self.directory / "records"

    @staticmethod
    def _digest(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _record_path(self, asset_id: str) -> Path:
        if not _ASSET_ID.fullmatch(asset_id):
            raise ValueError("Invalid asset id")
        return self.records_dir / f"{asset_id}.json"

    def import_file(
        self, source_path: str | Path, *, asset_id: str, name: str, kind: str,
        source: str, author: str, license_id: str, license_url: str = "",
        attribution: str = "", allowed_uses: tuple[str, ...] = ("personal",),
        rights_status: str = "review_required",
    ) -> AssetRecord:
        source_file = Path(source_path).expanduser().resolve(strict=True)
        if not source_file.is_file():
            raise ValueError("Asset source must be a regular file")
        record_path = self._record_path(asset_id)
        if record_path.exists():
            raise FileExistsError(f"Asset already exists: {asset_id}")
        record = AssetRecord(
            asset_id=asset_id, name=name, kind=kind,
            relative_path=f"files/{asset_id}_{source_file.name}", source=source,
            author=author, license_id=license_id, license_url=license_url,
            attribution=attribution, allowed_uses=allowed_uses,
            rights_status=rights_status, sha256=self._digest(source_file),
        )
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.records_dir.mkdir(parents=True, exist_ok=True)
        destination = (self.directory / record.relative_path).resolve()
        if self.directory not in destination.parents:
            raise ValueError("Asset destination escapes catalog")
        fd, temporary_name = tempfile.mkstemp(prefix=f".{asset_id}-", suffix=".tmp", dir=self.files_dir)
        os.close(fd)
        temporary = Path(temporary_name)
        try:
            shutil.copyfile(source_file, temporary)
            if self._digest(temporary) != record.sha256:
                raise OSError("Asset checksum changed during import")
            os.replace(temporary, destination)
            payload = json.dumps(record.to_dict(), indent=2, sort_keys=True) + "\n"
            record_tmp = record_path.with_suffix(".json.tmp")
            record_tmp.write_text(payload, encoding="utf-8")
            os.replace(record_tmp, record_path)
        except Exception:
            temporary.unlink(missing_ok=True)
            destination.unlink(missing_ok=True)
            record_path.with_suffix(".json.tmp").unlink(missing_ok=True)
            raise
        return record

    def get(self, asset_id: str) -> AssetRecord:
        with self._record_path(asset_id).open("r", encoding="utf-8") as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError("Asset record must be an object")
        record = AssetRecord.from_dict(data)
        file_path = (self.directory / record.relative_path).resolve(strict=True)
        if self.directory not in file_path.parents or not file_path.is_file():
            raise ValueError("Asset file is missing or outside the catalog")
        if self._digest(file_path) != record.sha256:
            raise ValueError("Asset checksum mismatch")
        return record

    def list_records(self) -> list[AssetRecord]:
        if not self.records_dir.exists():
            return []
        records = []
        for path in sorted(self.records_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError(f"Invalid asset record: {path.name}")
            records.append(AssetRecord.from_dict(data))
        return records

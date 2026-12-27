"""Validated application settings with user-level TOML overrides."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from platformdirs import user_data_dir


@dataclass(frozen=True)
class AppSettings:
    app_name: str
    theme: str
    autosave_interval_seconds: int
    backup_count: int
    default_fps_num: int
    default_fps_den: int
    default_width: int
    default_height: int
    ffmpeg_path: str
    ffprobe_path: str
    data_dir: Path


class SettingsService:
    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = config_path or Path(user_data_dir("MSR AI Video Editor", "MSR Tech")) / "config.toml"

    def load(self) -> AppSettings:
        raw: dict[str, Any] = {}
        if self.config_path.exists():
            with self.config_path.open("rb") as stream:
                raw = tomllib.load(stream)
        app = raw.get("application", {})
        project = raw.get("project", {})
        media = raw.get("media", {})
        data_dir = self.config_path.parent
        settings = AppSettings(
            app_name=str(app.get("name", "MSR AI Video Editor")),
            theme=str(app.get("theme", "dark")).lower(),
            autosave_interval_seconds=int(app.get("autosave_interval_seconds", 60)),
            backup_count=int(app.get("backup_count", 5)),
            default_fps_num=int(project.get("default_fps_num", 30)),
            default_fps_den=int(project.get("default_fps_den", 1)),
            default_width=int(project.get("default_width", 1920)),
            default_height=int(project.get("default_height", 1080)),
            ffmpeg_path=os.path.expandvars(str(media.get("ffmpeg_path", ""))),
            ffprobe_path=os.path.expandvars(str(media.get("ffprobe_path", ""))),
            data_dir=data_dir,
        )
        self._validate(settings)
        data_dir.mkdir(parents=True, exist_ok=True)
        return settings

    def update(self, values: dict[str, Any]) -> AppSettings:
        """Persist a deliberately small allowlist of user-editable settings."""
        current = self.load()
        allowed = {"theme", "autosave_interval_seconds", "backup_count"}
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(f"Unsupported settings: {', '.join(sorted(unknown))}")
        merged = {key: getattr(current, key) for key in allowed}
        merged.update(values)
        if merged["theme"] not in {"dark", "light"}:
            raise ValueError("theme must be 'dark' or 'light'")
        if int(merged["autosave_interval_seconds"]) < 10:
            raise ValueError("autosave interval must be at least 10 seconds")
        if not 1 <= int(merged["backup_count"]) <= 50:
            raise ValueError("backup count must be between 1 and 50")
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(
            "[application]\n"
            f'theme = "{merged["theme"]}"\n'
            f'autosave_interval_seconds = {int(merged["autosave_interval_seconds"])}\n'
            f'backup_count = {int(merged["backup_count"])}\n',
            encoding="utf-8",
        )
        return self.load()

    @staticmethod
    def _validate(settings: AppSettings) -> None:
        if settings.theme not in {"dark", "light"}:
            raise ValueError("application.theme must be 'dark' or 'light'")
        if settings.autosave_interval_seconds < 10:
            raise ValueError("autosave interval must be at least 10 seconds")
        if not 1 <= settings.backup_count <= 50:
            raise ValueError("backup_count must be between 1 and 50")
        if settings.default_fps_num <= 0 or settings.default_fps_den <= 0:
            raise ValueError("frame-rate numerator and denominator must be positive")
        if settings.default_width <= 0 or settings.default_height <= 0:
            raise ValueError("project dimensions must be positive")

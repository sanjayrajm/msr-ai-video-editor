# Development setup

## Requirements
- Python 3.10 or newer
- FFmpeg and FFprobe on PATH for video/audio inspection, thumbnails, waveforms and proxies
- Windows 10/11 recommended; Linux/macOS can be used for development

Install FFmpeg using the official package for your operating system, then verify `ffmpeg -version` and `ffprobe -version` from a new terminal. The application can launch without FFmpeg, but media probing and derived-media actions report that the tools are unavailable.

## Setup

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## Run and test

```bash
python -m app.main
pytest
ruff check .
```

Settings, SQLite metadata, logs, backups and recovery snapshots are stored in the OS user-data directory. Project files are portable JSON manifests with the `.msrproj` extension. Source media is referenced in place; imports do not copy, rename or modify original files. Generated thumbnails, waveforms and proxies are kept in the application cache.

## Phase status

Phase 01 foundation, Phase 02 media ingestion/playback, and Phase 03 timeline/editing source implementations are committed. Runtime verification on a clean target environment is still required. Phases 04–08 remain planned and untouched.

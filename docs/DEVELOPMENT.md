# Development setup

## Requirements
- Python 3.10 or newer
- FFmpeg and FFprobe recommended (required by later media phases)
- Windows 10/11 recommended; Linux/macOS can be used for development

## Setup
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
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

Settings, SQLite metadata, logs, backups and recovery snapshots are stored in the OS user-data directory. Project files are portable JSON manifests with the .msrproj extension. Source media is not copied into the database or modified.

Only Phase 01 is implemented in this codebase. Later phase features remain out of scope.

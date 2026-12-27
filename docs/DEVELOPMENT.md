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

Phase 01 foundation, Phase 02 media ingestion/playback, Phase 03 timeline/editing, and Phase 04 AI analysis foundations are implemented in source. Phase 04 provides deterministic CPU analysis, optional faster-whisper and OpenCV adapters, and an AI Assistant workspace for local scene scans, transcription, job-result inspection, edit-plan review and explicit timeline application. Install optional extras with `pip install -e '.[ai-speech]'` or `pip install -e '.[ai-vision]'`. Model downloads are not started automatically. Direct scene/transcription launch and explicit plan-to-timeline application are integrated; model selection/download UX and persistent job/plan history remain future work. Runtime verification on a clean target environment is still required. Phases 05–08 remain planned.

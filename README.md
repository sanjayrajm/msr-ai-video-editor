# MSR AI Video Editor

A modular, local-first desktop video editor for creators. The project is limited to exactly **eight development phases**.

## Project scope

- Desktop editing workspace for Windows.
- AI-assisted editing with creator approval.
- Media management, timeline editing, effects, audio and subtitles.
- YouTube long-form and Shorts workflows.
- DaVinci Resolve and YouTube integrations through supported APIs.

## Eight-phase roadmap

| Phase | Name | Outcome |
|---|---|---|
| 01 | Foundation & Application Core | Desktop shell, configuration, logging, project persistence and diagnostics |
| 02 | Media Ingestion & Playback | Import, inspect, preview, thumbnails, waveforms, proxies and cache |
| 03 | Timeline & Editing Engine | Multitrack timeline, clip operations, commands, keyframes and serialization |
| 04 | AI Intelligence & Auto-Editing | Speech, scenes, silence, highlights and reviewable edit plans |
| 05 | Creative Editing Studio | Effects, transitions, color, audio, subtitles, titles and thumbnails |
| 06 | YouTube Shorts & Workflow Automation | Vertical reframing, highlight-to-Shorts, batch jobs and editing assistant |
| 07 | DaVinci Resolve & YouTube Integrations | Resolve adapter, OAuth, resumable upload and publishing workflows |
| 08 | Quality, Packaging & Release | Automated tests, security, performance, packaging and release |

## Phase documents

1. [Phase 01 – Foundation & Application Core](phases/PHASE-01-FOUNDATION.md)
2. [Phase 02 – Media Ingestion & Playback](phases/PHASE-02-MEDIA-ENGINE.md)
3. [Phase 03 – Timeline & Editing Engine](phases/PHASE-03-TIMELINE-ENGINE.md)
4. [Phase 04 – AI Intelligence & Auto-Editing](phases/PHASE-04-AI-ENGINE.md)
5. [Phase 05 – Creative Editing Studio](phases/PHASE-05-CREATIVE-STUDIO.md)
6. [Phase 06 – YouTube Shorts & Workflow Automation](phases/PHASE-06-SHORTS-AUTOMATION.md)
7. [Phase 07 – DaVinci Resolve & YouTube Integrations](phases/PHASE-07-INTEGRATIONS.md)
8. [Phase 08 – Quality, Packaging & Release](phases/PHASE-08-PRODUCTION-RELEASE.md)

## Phase 01 implementation

- PySide6 desktop shell with New/Open/Save project actions.
- Typed, validated user settings with TOML persistence.
- SQLite metadata database and versioned migration.
- Versioned JSON project manifests using the `.msrproj` extension.
- Recent-project tracking, autosave snapshots and rotating project backups.
- Rotating application logs and environment diagnostics.
- Settings and About dialogs, shared dark/light themes.
- Initial pytest coverage for settings, project serialization and migrations.

## Phase 02 implementation

- FFprobe-backed media metadata inspection and stable asset fingerprints.
- Import validation for video, audio, image and subtitle formats; original files remain in place.
- SQLite media-bin records with search, type filtering, sorting and missing-file relinking.
- Qt Multimedia preview with play/pause, seek, frame-step controls, time display and volume.
- FFmpeg thumbnail, contact-sheet, waveform and proxy generation services.
- Project-scoped cache, derived-asset references and cancellable background jobs.
- Tests for media probing, import validation and database migration.

FFmpeg and FFprobe must be installed separately and available on PATH for media inspection and derived-media generation.

## Phase 03 implementation

- Rational frame-rate sequence models, multitrack video/audio tracks, clips, markers, transitions and keyframes.
- Frame-based insert, move, trim, split, duplicate, delete, ripple-delete, slip, roll and slide operations.
- Snapping to clip boundaries, sequence boundaries and markers.
- Group metadata, nested-sequence metadata and track mute/solo/visibility/lock state.
- Command-based undo/redo foundation.
- Versioned timeline serialization embedded in the portable project manifest.
- Timeline validation and renderer-neutral Render IR compilation.
- Initial multitrack timeline UI integrated with project save and autosave.

## Phase 04 implementation

- Cancellable background AI job manager with progress, retry, job history and resume for failed/cancelled jobs.
- Provider-neutral timestamped transcription and word-alignment data contracts, plus filler-word detection.
- Deterministic PCM silence and voice-activity analysis.
- Scene-boundary detection from normalized frame descriptors.
- Explainable highlight scoring and configurable smart-highlight edit-plan generation.
- Pluggable face/object detection interface and local/cloud model provenance registry.
- Optional faster-whisper local transcription adapter and OpenCV scene/face detection adapters.
- Integrated AI Assistant desktop tab for scene scanning, local transcription, job monitoring and explicit edit-plan review.
- Persist local AI job metadata and complete edit-plan review state in an application-data SQLite history store; inference result objects are intentionally not persisted.
- Restore persisted job metadata in the AI Assistant monitor as read-only history entries; old inference results and executable task callables are not reconstructed.
- Approved AI plans can be applied as editable, undoable timeline clips.
- Validated edit-plan schema with confidence, source ranges, warnings, and explicit approve/reject workflow.
- Deterministic tests run without downloading model weights, cloud access or GPU hardware.

Model-specific inference adapters and the interactive AI review UI are extension points; this phase establishes tested analysis foundations without bundling model weights or uploading media. The model registry supports provider filtering, stable provider discovery, explicit model selection, local-only enforcement, hardware compatibility checks and catalog removal. Registry selection never silently switches to another model or downloads weights. The AI Assistant now lets users explicitly register and select an already-downloaded local Whisper model folder before transcription; it will not silently download a model or start transcription without a selected local model. The selected folder path is saved in the application data directory and restored on restart only if the folder still exists; no model files or credentials are copied into the preference file. The AI Assistant also exposes a registered-model catalog with provider filtering, model metadata inspection, and safe unregistering; removing a catalog entry never deletes the user's model files. Local Ollama discovery is also available through `OllamaCatalog`: it queries only the loopback Ollama HTTP endpoint, lists models already installed, and registers local model metadata without downloading weights or sending media to a remote service. Ollama does not provide reliable license metadata in its model list, so the catalog explicitly asks users to verify each model's license. The optional `OllamaEditPlanner` can also request structured edit suggestions from a selected local Ollama model using analysis summaries and source durations only; it does not send media files or paths. Returned ranges and asset IDs are validated, and generated plans remain proposed until a user explicitly approves them. The AI Assistant now exposes an explicit local Ollama discovery action, a selector populated only from registered local Ollama models, analysis-summary and editing-goal fields, and a background plan-generation action. Completed plans are added to persistent review history; network failures are surfaced in the job monitor. The UI sends only asset IDs, durations and user-entered analysis context to the local Ollama endpoint, and never applies a generated plan automatically.

The AI Assistant also includes **Use latest scene + transcript analysis**, which assembles the newest successful scene-cut timestamps/confidence scores and timestamped transcript excerpts into the Ollama planning summary. It handles missing analysis without queueing a plan. Only analysis metadata and transcript text are sent to the loopback Ollama service; source media paths and bytes are excluded. When a project is open, scene results are matched by source filename and transcripts by project asset ID; results for media no longer in the project are excluded.

## Phase 05 implementation (in progress)

- Serializable non-destructive effect instances and parameter registry.
- Frame-based cut, dissolve and directional wipe transition contracts.
- Strict 3D `.cube` LUT parsing and trilinear sampling.
- SRT parsing/export with validated millisecond timing.
- Validated FFmpeg audio filter-chain generation for gain, fades, high/low-pass filtering and compression.
- Color correction model for exposure, contrast, saturation, temperature and tint, with non-destructive FFmpeg video rendering; optional validated 3D `.cube` LUTs can be applied through FFmpeg `lut3d`.
- Title/lower-third overlay models with frame-timed FFmpeg drawtext rendering and safe textfile-based overlays; thumbnail layout models and motion-graphics capability contracts.
- Versioned JSON effect presets with path-safe IDs, atomic writes and round-trip loading.
- UI panels, ASS support and subtitle/title video rendering are available. Timeline export resolves media IDs, trims and normalizes clips, inserts gaps, applies transitions, mixes delayed audio, and supports effects, color correction, LUTs and title overlays. The Timeline UI exposes non-destructive MP4 export. Multi-layer export composites visible video tracks in track order; per-clip opacity, position and scale are stored in the project timeline manifest and restored on reopen. The current multi-layer compositor supports alpha fades for clip transitions; advanced per-layer blend modes and live compositing preview remain follow-up work.

## Architecture principles

- **Local-first:** source media remains on the user's machine by default.
- **Modular:** UI, project model, persistence, media, AI and integrations are separated.
- **Non-destructive:** original media is never overwritten by project edits.
- **Frame-accurate:** timeline time bases will use integer/rational representations.
- **Human-in-the-loop:** AI proposals require creator review and approval.
- **Capability-aware:** integrations report unsupported operations instead of pretending success.

## Technology

Python 3.10+, PySide6, SQLite, platformdirs, and optional FFmpeg/FFprobe and PyTorch integrations.

## Development

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
python -m app.main
```

Run tests with `pytest` and lint with `ruff check .`.

## Current status

**Phase 01–04 foundations and Phase 05 creative engine foundations are committed; runtime verification is still required.** Phase 05 includes standalone creative renderers and a timeline-to-FFmpeg export path. The export UI currently supports one visible video track with audio tracks; multi-layer video compositing, live color preview and persistence of clip-level creative settings remain follow-up work.
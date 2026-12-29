# Phase 02B Integration Guide

- UI entry: ui/creative_studio/audio_workflow_panel.py, registered by ui/shell/main_window.py.
- SFX model/catalog: creative/audio/sfx.py backed by creative/assets/AssetCatalog.
- Voice settings/filter: creative/audio/voice.py.
- Runtime renderer: creative/audio/runtime.py.
- Existing audio filter and crossfade modules remain reusable.
- Runtime requires FFmpeg on PATH. Qt Multimedia is used for local preview.
- SFX files are imported into the local AssetCatalog. Rights metadata must be reviewed before public distribution.
- Voice-enhanced output is a new file; the source remains untouched.
- Google AI Studio consumes repository files as handoff context; no direct connection is configured.

# MSR AI Video Editor

A modular, local-first video editing application and companion integration toolkit for YouTube creators. The project is planned in exactly **eight development phases**.

## Project scope

- Desktop video editing workspace for Windows.
- AI-assisted editing with creator approval.
- Media management, timeline editing, effects, audio and subtitles.
- YouTube long-form and Shorts workflows.
- DaVinci Resolve integration through supported scripting and interchange capabilities.
- Export, validation and YouTube publishing.

## Eight-phase roadmap

| Phase | Name | Outcome |
|---|---|---|
| 01 | Foundation & Application Core | Runnable desktop shell, configuration, logging, project persistence and system checks |
| 02 | Media Ingestion & Playback | Import, inspect, preview, thumbnails, waveforms, proxies and cache |
| 03 | Timeline & Editing Engine | Multitrack timeline, clip operations, commands, keyframes and project serialization |
| 04 | AI Intelligence & Auto-Editing | Speech, scenes, silence, vision, highlights and reviewable edit plans |
| 05 | Creative Editing Studio | Effects, transitions, color, audio, subtitles, titles and thumbnails |
| 06 | YouTube Shorts & Workflow Automation | Vertical reframing, highlight-to-Shorts, batch jobs and editing assistant |
| 07 | DaVinci Resolve & YouTube Integrations | Resolve adapter, OAuth, resumable upload and publishing workflows |
| 08 | Quality, Packaging & Release | Automated tests, security, performance, Windows packaging and release process |

## Phase documents

1. [Phase 01 – Foundation & Application Core](phases/PHASE-01-FOUNDATION.md)
2. [Phase 02 – Media Ingestion & Playback](phases/PHASE-02-MEDIA-ENGINE.md)
3. [Phase 03 – Timeline & Editing Engine](phases/PHASE-03-TIMELINE-ENGINE.md)
4. [Phase 04 – AI Intelligence & Auto-Editing](phases/PHASE-04-AI-ENGINE.md)
5. [Phase 05 – Creative Editing Studio](phases/PHASE-05-CREATIVE-STUDIO.md)
6. [Phase 06 – YouTube Shorts & Workflow Automation](phases/PHASE-06-SHORTS-AUTOMATION.md)
7. [Phase 07 – DaVinci Resolve & YouTube Integrations](phases/PHASE-07-INTEGRATIONS.md)
8. [Phase 08 – Quality, Packaging & Release](phases/PHASE-08-PRODUCTION-RELEASE.md)

## Architecture principles

- **Local-first:** source media and project files remain on the user's machine by default.
- **Modular:** UI, project model, media processing, AI, timeline, rendering and integrations communicate through explicit interfaces.
- **Non-destructive:** edits are stored as project instructions; original media is not overwritten.
- **Frame-accurate:** timeline positions use integer frame/time-base representations rather than floating-point seconds as the source of truth.
- **Human-in-the-loop:** AI proposes edits; users can inspect, adjust and approve them.
- **Capability-aware integrations:** unsupported host operations are reported clearly and never simulated as successful.
- **Testable:** each phase has explicit acceptance criteria and regression requirements.

## Planned technology direction

Python, PySide6, FFmpeg/FFprobe, SQLite, SQLAlchemy, PyTorch and optional AI models. DaVinci Resolve and YouTube integrations are isolated adapters. Exact versions and optional dependency groups will be pinned when implementation begins.

## Development policy

Implement phases in order. A phase is complete only when its acceptance criteria pass, its tests are green, its documentation is updated and its changes are committed. The phase documents define the intended scope; they do not claim that features are already implemented.

## Current status

**Planning / architecture stage.** This repository currently contains the eight-phase development plan. Application implementation will be added phase by phase.

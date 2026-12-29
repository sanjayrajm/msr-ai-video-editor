# Phase 02B — Complete Audio Workflow Integration

Status: implementation PR; validation pending. Parent baseline: Phase 02 Audio/SFX foundation merged in PR #6.

## Goal
Complete the usable desktop audio workflow on top of existing Phase 02 contracts without replacing the canonical eight-phase roadmap. Phase 02B is an extension milestone, not a renumbering of the main product phases.

## Scope
- SFX catalog UI: import, search, category filter, metadata, rights status and local preview.
- Voice enhancement UI: bounded denoise, high/low-pass, compression and loudness settings.
- Non-destructive FFmpeg render to a distinct output path with atomic finalization.
- Reuse Phase 01 AssetCatalog and Phase 02 SFX placement contracts.
- Capability-aware voice isolation: never report neural separation as available without a real installed and license-reviewed backend.
- Google AI Studio handoff documentation and schemas.

## Reliability
FFmpeg execution uses subprocess argument arrays, not shell interpolation. Source media is never overwritten. Missing FFmpeg and unsupported codecs produce actionable errors.

## Explicit remaining capability
Neural voice isolation is not claimed by this delivery. A backend protocol exists, but a concrete model adapter, model licensing review, packaging, CPU/GPU profile, and real stem-separation acceptance corpus are required before enabling it.

## Exit criteria
UI reachable, catalog import/search/preview functional, voice enhancement creates a new output file, tests and CI pass on exact PR head. Full drag/drop timeline placement and persistence must not be claimed unless connected to the timeline command and serialization layer.

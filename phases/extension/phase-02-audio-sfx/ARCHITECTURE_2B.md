# Phase 02B Complete Audio Workflow Architecture

Phase 02B completes the user-facing integration of the Phase 02 audio foundation. It is an extension milestone and does not change the canonical eight-phase product roadmap.

## Layers
- UI: PySide6 Audio Intelligence tab.
- Catalog: SFXCatalog and shared AssetCatalog.
- Processing: validated VoiceEnhancementSettings and FFmpeg runtime.
- Preview: Qt Multimedia local file playback.
- Timeline contract: frame-based SFXPlacement; future command/serialization integration must use the sequence frame rate.
- Handoff: documentation, schemas and prompts supplied to Google AI Studio as repository context only.

## Reliability
Non-destructive source handling, atomic output finalization, subprocess argument arrays, bounded filter settings, capability-aware optional ML and explicit rights state.

## Exit criteria
UI reachable, catalog import/search/preview functional, voice enhancement creates verified output, tests and CI pass on exact PR head. No model-dependent capability is misrepresented.

# Google AI Studio Handoff Prompts — Phase 02
Supply the full repository and this phase directory as context. Google AI Studio is not connected directly to GitHub by this phase.

## System role
Act as a senior Python desktop-audio engineer. Extend the existing PySide6 MSR AI Video Editor. Preserve module boundaries, local-first behavior, non-destructive editing and Phase 01 asset/license logic. Do not claim an adapter or feature works until tests and runtime checks prove it.

## SFX browser
Build a searchable SFX browser over creative.audio.sfx.SFXCatalog and creative.assets.AssetCatalog. Show category, duration if known, source, author, license, attribution and rights status. Preview user-owned/local files and support frame-based timeline placement. Unreviewed external assets must not be marked cleared for distribution. Never scrape platform audio.

## Voice enhancement
Build A/B preview using VoiceEnhancementSettings and the FFmpeg filter builder. Render to a new derived file, preserve source audio, support cancellation and display processing metadata. Check FFmpeg and required filter availability before accepting a job.

## Voice isolation
Use only an installed, license-reviewed VoiceIsolationBackend. If unavailable, show MODEL_NOT_INSTALLED and setup guidance. Do not pretend denoise filters are neural stem separation.

## Timeline integration
Connect SFXPlacement to the existing frame-based timeline and undo/redo command system. Use sequence frame rate for conversion. Validate asset IDs and rights before rendering. Add deterministic backend and UI tests.

# Google AI Studio Handoff — Phase 02B

Use this repository as source context; this project does not establish a direct Google AI Studio connector.

Act as a senior Python/PySide6 audio application engineer. Preserve the existing AssetCatalog, SFXCatalog, VoiceEnhancementSettings, timeline timebase and local-first architecture. Build an accessible SFX browser with import, search, category, rights/provenance display and local preview. Build voice enhancement as a non-destructive FFmpeg render with validated controls, progress, cancellation and source checksum preservation. Do not represent denoise as neural voice isolation.

For future timeline integration, use SFXPlacement integer frames and the canonical sequence frame rate; create undoable commands and versioned project serialization. Reject unknown asset IDs and rights-ineligible distribution. Never execute model-generated shell or Python code.

Before reporting completion, run unit tests, lint, Windows/Ubuntu CI and FFmpeg real-render tests. Report unavailable model backends and skipped integration checks explicitly.

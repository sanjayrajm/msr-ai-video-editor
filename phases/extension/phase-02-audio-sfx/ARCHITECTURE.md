# Creator Studio Extension Phase 02 — Audio Intelligence & SFX
Status: implementation foundation; neural voice isolation is not shipped.
Parent: merged Extension Phase 01 Asset & Template Foundation.
Target: Python 3.10+, existing PySide6 app, AssetCatalog and FFmpeg.

## Goals
- Search, classify and manage user-owned, original or licensed sound effects.
- Represent SFX placement in integer timeline frames with bounded gain, fades and ducking.
- Provide deterministic FFmpeg voice cleanup filters for denoise, filtering, compression and loudness normalization.
- Define an optional neural voice-isolation adapter and report unavailable models honestly.
- Preserve source media and license/provenance metadata.

## Boundaries
Do not scrape or copy CapCut, YouTube or Instagram libraries, proprietary templates, music or sounds. External assets remain review_required until license and allowed-use review. This phase does not claim neural separation or real-time UI.

## Modules
- creative/audio/sfx.py: SFX categories, catalog facade and frame placement model.
- creative/audio/voice.py: enhancement settings/filter builder and isolation capability protocol.
- creative/assets: shared checksum and rights-aware asset storage.
- Existing timeline and render modules: future placement/render integration.

## Acceptance
Metadata search and rights filtering work; placement bounds reject invalid values; voice filter output is deterministic; missing isolation models report a capability error; source files are never overwritten.

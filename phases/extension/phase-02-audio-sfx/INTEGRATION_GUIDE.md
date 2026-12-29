# Phase 02 Integration Guide
## Reuse
- creative.assets.AssetCatalog: import, provenance, license state and SHA-256.
- creative.audio.filters: general gain/fade/filter generation.
- creative.audio.crossfade: audio crossfade generation.
- timeline: frame-based sequence and clip timing.
- project/storage: persist references, not duplicate source media.

## Runtime
- Python 3.10+.
- FFmpeg with afftdn, highpass, lowpass, acompressor and loudnorm filters for the enhancement chain.
- No neural isolation dependency is bundled. Add one only after license, platform, model-size, CPU/GPU and offline behavior review.

## Google AI Studio handoff
Provide the repository and this phase directory to AI Studio as project context. Ask it to implement UI and application wiring against these contracts. This phase does not connect AI Studio to GitHub. Review, test and commit any generated changes through the normal PR workflow.

## Asset rights
Use original recordings, user-owned files or packs whose exact license permits the intended distribution. Store license text and attribution. Do not download or redistribute proprietary CapCut, Instagram or YouTube libraries.

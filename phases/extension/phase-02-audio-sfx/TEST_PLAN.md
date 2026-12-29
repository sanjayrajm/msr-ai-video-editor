# Phase 02 Test Plan
## Unit tests
- SFX import records provenance and checksum.
- Search by name/category and hide review_required records when requested.
- Metadata sidecar round-trip and malformed metadata.
- Placement frame, fade, gain and ducking boundaries.
- Voice settings bounds and deterministic filter generation.
- Missing isolation model reports MODEL_NOT_INSTALLED.

## Integration tests
- Import fixture, verify source unchanged and catalog checksum valid.
- Resolve SFX references and compile placements to timeline frames.
- Run FFmpeg against a generated tone fixture when installed; otherwise report explicit skip.
- Verify cancellation and failed-render cleanup.
- CI matrix: Windows and Ubuntu, Python 3.11 and 3.12.

## Gate
Required CI jobs must pass on the exact PR head SHA. Optional FFmpeg/model tests must report explicit skip reasons. A skipped model test is not a pass for neural isolation.

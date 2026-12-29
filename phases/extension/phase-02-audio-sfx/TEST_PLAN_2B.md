# Phase 02B Test Plan

- SFX catalog import, category/search and rights-state display.
- Preview resolves catalog-managed files only.
- Voice filter validation rejects invalid frequencies and values.
- FFmpeg runtime rejects same source/output, missing executable and invalid source.
- Failed render removes temporary output; successful render atomically finalizes destination.
- Source bytes remain unchanged after processing.
- UI construction and signal wiring are smoke-tested with offscreen Qt where CI supports Qt Multimedia.
- Windows and Ubuntu, Python 3.11 and 3.12.
- FFmpeg integration fixture should generate a short tone/video, render enhanced output, probe output and compare source checksum.
- Neural isolation is a separate capability gate and must not pass based on denoise-only output.

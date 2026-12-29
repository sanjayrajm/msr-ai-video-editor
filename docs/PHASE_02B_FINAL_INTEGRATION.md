# Phase 02B — Final Audio Integration

## Implemented in this branch
- Dedicated PySide6 Audio Studio panel for local SFX catalog browsing, import and preview.
- Qt drag-and-drop from catalog items into frame-based SFX placement entries.
- Versioned .msraudio save/restore for SFX placements, audio tracks, frame rate and master gain.
- FFmpeg multi-track mix export with loudness and true-peak controls.
- Optional local Demucs vocal isolation. Model weights are never downloaded automatically.
- Contract tests for drag payload validation, frame conversion, persistence and model capability.

## Runtime constraints and honest status
- The panel is a reusable workspace component; the application shell must register it as a visible tab before end users can reach it.
- SFX placements persist in the audio project manifest. They are not yet converted into the general-purpose video sequence renderer's audio clips.
- Mixing requires existing tracks with valid local source paths; the panel does not fabricate tracks.
- Neural isolation requires a compatible Demucs CLI and a pre-provisioned local model repository.
- Imported assets remain review_required until license and usage rights are verified.

## Verification
Run python -m pytest -q on Python 3.11 and 3.12 on Windows and Ubuntu. Real-media acceptance requires FFmpeg and a separately provisioned, license-reviewed Demucs model.

# Phase 02B Validation Rules

- SFX assets must be managed by AssetCatalog and retain SHA-256, author, source, license and allowed-use metadata.
- Newly imported assets remain review_required until reviewed.
- Audio input must be an existing regular file; output must differ from input.
- FFmpeg is resolved before processing; arguments are passed as an array.
- Filter settings must be finite and within VoiceEnhancementSettings bounds.
- Temporary output is created in the destination directory and atomically renamed only after successful non-empty output.
- A failed process must not leave a partial final file.
- Neural isolation requires a real configured backend and explicit model capability state.
- Never scrape or bundle proprietary CapCut, YouTube or Instagram audio.

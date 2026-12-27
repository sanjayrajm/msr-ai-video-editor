# Phase 02 – Media Ingestion & Playback

## Goal

Build a dependable media pipeline for importing, inspecting, organizing and previewing source assets without modifying originals.

## Scope

1. Import video, audio, image and supported subtitle files.
2. Validate file existence, readability, size and supported media types.
3. Probe codecs, duration, frame rate, resolution, pixel format, sample rate and channel layout with FFprobe.
4. Create media-bin organization, search, sorting, filtering and relinking.
5. Generate thumbnails, contact sheets and audio waveforms.
6. Build a preview player with seek, play/pause, frame stepping, volume and time display.
7. Generate optional proxy files for smoother editing.
8. Implement cache indexing, eviction and regeneration.
9. Track source media identity and detect changed or missing files.
10. Provide background jobs with progress, cancellation and error reporting.

## Proposed package areas

- `media/importer/`: import orchestration and validation.
- `media/probe/`: FFprobe wrapper and metadata models.
- `media/thumbnails/`: thumbnail and contact-sheet jobs.
- `media/waveforms/`: waveform generation.
- `media/proxy/`: proxy profiles and generation.
- `media/cache/`: cache index, cleanup and invalidation.
- `ui/media_browser/`: media bin and asset inspector.
- `ui/preview/`: playback and preview controls.

## Key interfaces

- `MediaImporter.import_files(paths)`
- `MediaProbe.inspect(path)`
- `ThumbnailService.generate(asset_id)`
- `ProxyService.create(asset_id, profile)`
- `MediaRepository.find_missing()`
- `PreviewController.seek(frame_or_time)`

All FFmpeg/FFprobe calls must use argument arrays, not shell-concatenated command strings.

## Data model

Media asset records should include stable asset ID, project ID, original path, file fingerprint, media type, technical metadata, proxy path, thumbnail path, import status and last verification time.

## Deliverables

- Media import dialog and drag/drop support.
- Media browser with metadata inspector.
- Preview player.
- Thumbnail and waveform generation.
- Proxy generation and relinking workflow.
- Cache manager and background job reporting.

## Acceptance criteria

- Import supported sample video, audio and image assets.
- Metadata values are read from media probes, not guessed from file extensions.
- Missing or moved files can be relinked.
- Preview seek and playback remain responsive on supported test media.
- Proxy generation never overwrites source files.
- Cancelled jobs clean up temporary outputs safely.
- Tests cover corrupt, missing, unusual frame-rate and variable-frame-rate media.

## Exit gate

Phase 03 may rely on stable media IDs, source metadata, preview access and proxy references.

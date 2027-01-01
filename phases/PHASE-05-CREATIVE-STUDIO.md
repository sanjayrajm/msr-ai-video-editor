# Phase 05 – Creative Editing Studio

## Goal

Provide creator-facing visual, audio and graphics tools that produce a polished, editable video.

## Scope

1. Video effects pipeline with parameterized, serializable effects.
2. Transition library including cuts, dissolves and supported wipes.
3. Color correction controls for exposure, contrast, white balance, saturation and curves where feasible.
4. LUT import and application, including supported .cube formats.
5. Audio controls: gain, fades, EQ, compression and supported noise reduction.
6. Subtitle editor with SRT and ASS import/export, styling and timing adjustment.
7. Text/title overlays, lower thirds and reusable templates.
8. Motion-graphics template support with documented capabilities.
9. Thumbnail composition workspace.
10. Effect presets and user preset management.
11. Preview/render parity checks for supported effects.

## Proposed package areas

- `creative/effects/`
- `creative/transitions/`
- `creative/color/`
- `creative/lut/`
- `creative/audio/`
- `creative/subtitles/`
- `creative/titles/`
- `creative/motion_graphics/`
- `creative/thumbnails/`
- `creative/presets/`
- `ui/effects/`, `ui/color/`, `ui/audio/`, `ui/subtitles/`

## Design principles

- Effects are non-destructive and stored as parameters in the project.
- Every effect declares supported input/output formats and render requirements.
- Preview quality may be reduced, but final rendering must use declared quality settings.
- LUTs and templates must include attribution/license metadata when required.
- Audio processing must avoid clipping and preserve source media.

## Deliverables

- Effect and transition browser.
- Color correction and LUT workflow.
- Audio processing panel.
- Subtitle editor and export.
- Titles and lower-third templates.
- Thumbnail creator.
- Preset save/load functionality.

## Acceptance criteria

- Creative settings persist after project reopen.
- Supported effects render consistently with preview within documented tolerances.
- Subtitle timing and encoding round-trip correctly.
- Audio output is checked for clipping and missing streams.
- Invalid LUTs, fonts and templates fail with clear errors.
- Tests cover effect serialization, subtitle formats and audio filter generation.

## Exit gate

Phase 06 can compose Shorts from the same creative primitives without creating a separate, incompatible rendering system.

## Implementation progress

Committed foundations include serializable effect models, transition contracts, strict 3D `.cube` LUT loading/sampling, SRT round-trip, validated audio filter generation, title/lower-third models, thumbnail layout models and motion-graphics capability metadata. Color correction settings now generate FFmpeg `eq` and `colorbalance` filters. Effect presets now support versioned JSON round-tripping, path-safe IDs and atomic file replacement.

FFmpeg audio rendering now has a non-destructive helper: it builds an argument list (no shell), copies video streams when present, encodes processed audio, supports cancellation, writes to a sibling temporary file and atomically replaces the destination only after success. Tests cover output generation, source preservation, overwrite protection and temporary-file cleanup.\n\nOutstanding work: creator-facing UI panels, ASS support, actual effect/LUT render adapter, project-level persistence wiring, and preview/final-render parity tests.

The desktop shell now includes a Creative Studio tab with validated color correction controls, .cube LUT import/inspection, color preset saving, audio filter previews and non-destructive FFmpeg audio/video-copy rendering. LUT application to the preview/final video pipeline and project-linked preset persistence are still pending.

The desktop shell now includes a Subtitles & Titles tab. It supports importing/editing/exporting SRT and ASS subtitle cues, adding/removing cues, and creating frame-based title/lower-third overlays with font size, alignment, text color and normalized position. Title overlays can be exported as JSON sidecar data. ASS import currently normalizes inline style tags to plain text and ASS export uses a documented default style; full per-cue ASS style editing and timeline/project persistence are still pending.

A Thumbnail Creator desktop tab is now available. It provides a 1280×720 canvas, optional background image, editable title text, font size, normalized position, text/stroke colors, live preview and PNG export. The thumbnail model is validated by dedicated tests. This is a first text-over-background composition tool; multiple text layers, stickers, shapes and advanced image adjustments remain future enhancements.

## Subtitle burn-in rendering

The subtitle editor now includes **Burn subtitles into video**. It reads the current cue table, lets the user choose a source video and a separate MP4 destination, writes a temporary SRT file, and invokes FFmpeg's `subtitles` video filter to burn captions into a newly encoded H.264 video with AAC audio. The source file is never overwritten; output is written to a sibling temporary file and atomically moved into place only after FFmpeg succeeds. Cancellation and failure cleanup are supported in the render helper. FFmpeg builds must include the `subtitles` filter (libass) for this feature.

The renderer is covered by mocked subprocess tests for argument construction, source preservation, empty cue rejection and unsupported codec rejection. Title overlays can also be rendered directly into a separate video file, as described below.

## Title and lower-third rendering

The Subtitles & Titles tab now includes **Render titles into video**. It renders all created title overlays into a separate MP4 using FFmpeg's `drawtext` filter. The user selects the source video, supplies the sequence frame rate, and chooses a separate output path. Overlay frame ranges are converted to timestamps using that frame rate; horizontal alignment and normalized X/Y positions are applied by the renderer.

Title text is passed to FFmpeg through temporary UTF-8 text files rather than interpolated into filter expressions. The renderer validates frame rate and encoding options, preserves the source, supports cancellation, writes to a temporary output and atomically moves the completed render into place. FFmpeg must be built with the `drawtext` filter (commonly enabled through libfreetype).

Automated tests cover timed filter generation, textfile-based text handling, invalid frame rates, empty overlay lists and source overwrite protection. This first renderer supports text, size, color, alignment and normalized placement; font-family/weight fidelity, animated title keyframes, and full project/timeline persistence remain outstanding.


## Color correction and 3D LUT rendering

The Creative Studio color panel now has **Render color-graded video**. It renders the current exposure, contrast, saturation, temperature and tint settings into a separate MP4 output. If a valid 3D `.cube` LUT has been imported, the same render applies it after the color correction stage using FFmpeg's `lut3d` filter. The renderer validates the LUT before launching FFmpeg, uses an argument list (no shell), preserves the original media and atomically publishes the completed output. FFmpeg builds need the `lut3d` filter when a LUT is selected.

Tests cover color filter generation, optional LUT application, invalid LUT rejection before process launch, source preservation and overwrite protection. This integration is a first final-render path: interactive preview parity, LUT intensity/blending, timeline effect-stack composition and project-linked color settings remain outstanding.


## Effects and transitions rendering

The new **Effects & Transitions** desktop tab can render an ordered effect stack or join two clips with a transition. Supported effects are grayscale, Gaussian blur, sharpen, vignette, brightness/contrast and saturation. Effect parameters are allow-listed and range-checked before they are compiled into FFmpeg filters; arbitrary filter expressions from project data are rejected.

Two-clip transitions support a hard cut, dissolve, wipe-left and wipe-right. Dissolve and wipe durations are specified in frames and converted using the selected sequence FPS. The renderer uses FFmpeg's `concat` filter for cuts and `xfade` for dissolves/wipes. Both workflows write to a separate destination using the existing temporary-file/atomic-publish helper, and the source video files are not overwritten.

The transition renderer preserves the first clip's audio by default for backward compatibility and now also exposes explicit `concat` and `crossfade` audio modes. Hard-cut workflows can concatenate both audio streams; dissolve/wipe workflows can crossfade them over the video transition duration. These modes require both source clips to contain audio. Timeline multi-clip render-graph composition, transition softness, GPU acceleration and preview/final-render parity remain follow-up work. The UI asks for the first clip duration because automatic media probing is not yet wired into this panel.

Automated tests cover effect filter ordering, disabled effects, invalid/injected parameters, source preservation, output creation, and all four transition types plus invalid duration/overwrite cases.


## Linear audio crossfade rendering

The Audio Crossfade desktop tab now renders two selected audio files into a separate M4A output. The FFmpeg `acrossfade` filter uses the triangular (`tri`) fade curve for a linear crossfade, with a one-second default duration and a simple adjustable slider from 0.1 to 10 seconds. The rendering helper validates both source paths and settings, uses argument-list invocation (no shell), writes to a sibling temporary file, supports cancellation through the shared render helper, and atomically publishes the output. Source files are never overwritten. Both inputs must contain audio streams; this standalone tool does not yet read or modify timeline clips.

Dedicated tests cover the default and custom durations, linear filter selection, invalid duration values, FFmpeg graph construction, source preservation, missing inputs and overwrite protection.


## Shared video-look render contract

The single-track and multi-layer FFmpeg exporters now use one shared video-look compiler. It applies the same ordered effect stack, color-correction settings and optional validated 3D LUT chain, preventing those two export paths from drifting independently. The compiler is also exposed as a stable adapter point for a future processed-preview implementation. Automated tests verify filter ordering, effect-only operation, missing-LUT rejection and invalid color-settings rejection. This does not yet make the Qt playback preview render those effects live; processed preview integration and visual parity checks remain outstanding.


## Processed desktop preview

The Qt preview player can now render the shared effect/color/LUT filter chain into a disposable, reduced-resolution FFmpeg proxy without blocking the UI. The proxy is generated asynchronously and preserves the source audio stream. The player can return to the original media at the current playback position, and proxy failures fall back to original playback. Temporary preview files are isolated from source media and removed when the preview is reset or replaced. This first implementation is file-proxy based rather than frame-by-frame GPU processing; preview generation time depends on source duration and machine performance. Automated tests cover safe FFmpeg argument construction, shared-filter inclusion, source preservation, and invalid inputs.

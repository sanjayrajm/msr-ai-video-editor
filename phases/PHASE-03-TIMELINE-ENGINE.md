# Phase 03 – Timeline & Editing Engine

## Goal

Implement the non-destructive, frame-accurate editing model and the first usable multitrack editor.

## Scope

1. Timeline, sequence, track, clip and transition domain models.
2. Video and audio tracks with ordering, mute, solo, visibility and lock states.
3. Clip insert, move, trim, split, duplicate, delete and gap operations.
4. Ripple, roll, slip and slide editing where supported by the model.
5. Snapping to clip edges, playhead, markers and timeline boundaries.
6. Selection, multi-selection, grouping and basic nested sequences.
7. Frame-accurate time representation using rational time bases or integer ticks.
8. Undo/redo through reversible command objects.
9. Keyframe model for supported clip properties.
10. Timeline serialization, validation and schema versioning.
11. Timeline-to-render intermediate representation (IR).

## Proposed package areas

- `timeline/model/`: sequence, track, clip, marker and keyframe models.
- `timeline/commands/`: undoable edit commands.
- `timeline/operations/`: trim, split, move, ripple and snapping.
- `timeline/validation/`: overlap and reference validation.
- `timeline/serialization/`: versioned timeline persistence.
- `timeline/compiler/`: validated render IR.
- `ui/timeline/`: ruler, tracks, clip items, tools and interaction.

## Core invariants

- Timeline position and source in/out values must use a defined time base.
- A clip's source range must be valid and its duration must be non-negative.
- Moving a clip must not silently change its source range.
- Undo followed by redo must reproduce the same timeline state.
- Timeline edits must never modify original source media.
- The render compiler must reject invalid or unsupported operations with clear diagnostics.

## Key interfaces

- `TimelineService.execute(command)`
- `TimelineService.undo() / redo()`
- `TimelineRepository.save(sequence)`
- `TimelineValidator.validate(sequence)`
- `TimelineCompiler.compile(sequence)`

## Deliverables

- Multitrack timeline UI.
- Clip manipulation tools.
- Undo/redo and autosave integration.
- Markers and keyframe foundation.
- Versioned timeline document.
- Render IR schema and validation reports.

## Acceptance criteria

- User can create a sequence, add media to tracks and perform basic edits.
- Timeline remains frame-accurate across save/reopen.
- Undo/redo is deterministic for every implemented edit command.
- Snapping and selection behave consistently.
- Invalid clip ranges and missing media references are reported.
- Automated tests cover time-base conversions, edit operations and serialization.

## Exit gate

Phase 04 AI features must produce commands or render-IR-compatible edit plans; AI must not mutate UI widgets or bypass timeline validation.

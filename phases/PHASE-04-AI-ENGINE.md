# Phase 04 – AI Intelligence & Auto-Editing

## Goal

Add optional AI analysis that turns media into structured, explainable suggestions and editable timeline plans.

## Scope

1. AI task orchestrator with job state, cancellation, retries and progress.
2. Speech-to-text transcription with timestamps and optional word-level alignment.
3. Silence and pause detection with configurable thresholds.
4. Scene/shot boundary detection.
5. Optional face and object detection using pluggable model adapters.
6. Speaker/voice activity analysis where supported.
7. Highlight candidate extraction using configurable signals.
8. Filler-word candidate detection from transcription.
9. Smart-edit rules for user-selected editing styles.
10. Edit-plan review, confidence display and user approval.
11. Local model management and optional cloud-provider interface.
12. Model version, hardware requirements and license metadata.

## Proposed package areas

- `ai/orchestrator/`: job scheduling and task lifecycle.
- `ai/providers/`: local and optional remote model adapters.
- `ai/speech/`: transcription and alignment.
- `ai/audio_analysis/`: silence and voice activity.
- `ai/scene_detection/`: shot boundaries.
- `ai/vision/`: face/object detection adapters.
- `ai/highlights/`: candidate scoring.
- `ai/edit_plans/`: plan schema and validation.
- `ui/ai_assistant/`: analysis controls and review interface.

## AI edit-plan contract

An edit plan must include source asset IDs, source time ranges, proposed timeline positions, operation type, explanation, confidence where meaningful, model/tool provenance and warnings. Plans are suggestions until the user approves them.

## Safety and reliability

- Never silently delete source media.
- Never apply destructive edits to the only copy of a project.
- Make uncertain detections reviewable.
- Do not upload user media to cloud services without explicit selection and disclosure.
- Check model licenses and redistribution terms before bundling weights.
- Treat all model output as untrusted input and validate it before use.

## Deliverables

- Transcription and subtitle-timing data output.
- Silence and scene analysis.
- Highlight candidates.
- Reviewable edit-plan interface.
- Local model download/selection mechanism.
- AI job history and diagnostics.

## Acceptance criteria

- AI jobs can be started, monitored, cancelled and resumed where feasible.
- Analysis results retain source time references.
- User can inspect and reject every proposed edit.
- Invalid plans are rejected by the timeline validator.
- CPU-only fallback or clear unsupported-hardware messaging exists.
- Tests use short, redistributable sample media and deterministic fixtures.

## Exit gate

Phase 05 may consume AI analysis outputs, but all creative changes must remain editable and reversible.

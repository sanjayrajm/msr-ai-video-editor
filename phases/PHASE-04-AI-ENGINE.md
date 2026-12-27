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

## Implemented package areas

- `ai/orchestrator/`: cancellable job scheduling, progress, retries, snapshots and resume.
- `ai/providers/`: model registry with local/cloud, license and hardware metadata.
- `ai/speech/`: provider-neutral timestamped transcription and word-alignment contracts; filler-word candidates; optional local faster-whisper adapter (no implicit download).
- `ai/audio_analysis/`: deterministic silence and energy-based voice activity detection.
- `ai/scene_detection/`: scene boundary detection from normalized frame descriptors and optional OpenCV video adapter.
- `ai/vision/`: optional face/object detection provider contract, normalized detections and OpenCV Haar face adapter (no identity recognition).
- `ai/highlights/`: explainable weighted highlight scoring.
- `ai/edit_plans/`: validated plan schema, explicit review state and smart-highlight plan generation.
- `ai/edit_plans/timeline_adapter.py`: converts approved suggestions into frame-based clips.
- `ui/ai_assistant/`: integrated desktop workspace for scene/transcription jobs, job-result inspection and explicit plan approval/rejection/application.

## AI edit-plan contract

An edit plan includes source asset IDs, source time ranges, proposed timeline positions, operation type, explanation, confidence where meaningful, model/tool provenance and warnings. Plans remain suggestions until the user explicitly approves them. This phase does not apply edits directly to a timeline.

## Safety and reliability

- Never silently delete source media.
- Never apply destructive edits to the only copy of a project.
- Make uncertain detections reviewable.
- Do not upload user media to cloud services without explicit selection and disclosure.
- Check model licenses and redistribution terms before bundling weights.
- Treat all model output as untrusted input and validate it before use.
- No model weights are bundled; inference providers are optional adapters.

## Deliverables and current implementation boundary

- Implemented: job lifecycle, transcription data contracts, silence/voice activity analysis, scene boundary algorithm, highlight scoring, filler-word detection, vision adapter contract, model metadata registry, smart-highlight plans and deterministic tests.
- Remaining integration work: model selection/download UX, broader object-detection adapters and persistent job/plan history.

## Acceptance criteria

- AI jobs can be started, monitored, cancelled and resumed where feasible.
- Analysis results retain source time references.
- User can inspect and reject every proposed edit.
- Invalid plans are rejected before timeline integration.
- CPU-only deterministic fallback and hardware capability metadata exist.
- Tests use deterministic fixtures and require no network, model downloads or GPU.

## Exit gate

Phase 05 may consume AI analysis outputs, but all creative changes must remain editable and reversible.

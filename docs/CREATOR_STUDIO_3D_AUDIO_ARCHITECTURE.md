# Creator Studio, Audio Intelligence & 3D Motion Architecture

Status: Architecture proposal (Phase 0; design only)
Parent: latest main after PR #3
Delivery rule: one phase per pull request. Do not start the next phase until the current PR has been reviewed, required tests pass, and the latest CI run is green on the exact PR head SHA.

## Product direction

Extend MSR AI Video Editor into a local-first creator workstation with editable creator templates, video background removal, voice enhancement and isolation, searchable SFX and ambience, motion graphics, a 3D animation workspace, and prompt-to-edit / prompt-to-animation workflows.

This does not mean copying every CapCut, YouTube or Instagram asset. Do not scrape, redistribute or bundle proprietary templates, music, sounds, animations, fonts or platform media. Use official APIs/import flows, creator-owned files, original generated assets and assets whose license explicitly permits the intended use. Every external asset needs source, author, license, attribution, allowed-use notes and checksum.

## Architecture principles

1. Local-first, non-destructive source handling.
2. One canonical timeline using rational frame/time values for video, audio, titles, motion graphics and 3D.
3. Capability adapters for optional ML models and external tools; unavailable dependencies must report an honest capability state.
4. Human approval before AI plans mutate a timeline or render.
5. Reproducible render graphs with parameters, model/tool versions, source hashes and asset provenance.
6. Rights-aware asset catalog; no asset is distributable before license review.
7. Phase-gated delivery with one scoped PR and CI verification per phase.

## Proposed modules

- ui/creator_studio: template browser, background removal, audio tools and SFX browser.
- ui/motion3d: scene viewport, object/animation inspector and prompt panel.
- creative/templates: manifest schema, catalog and parameterized template instantiation.
- creative/background: segmentation, matting, mask stabilization, edge refinement and replacement.
- creative/audio: enhancement, isolation, denoise, loudness, SFX placement and ducking.
- creative/assets: catalog, provenance, license policy, import and cache.
- creative/motion_graphics: 2D/3D scene models and timeline bridge.
- creative/render: deterministic graph and preview/final render adapters.
- animation3d/scene: scene graph, cameras, lights, materials and transforms.
- animation3d/animation: keyframes, interpolation, constraints and clips.
- animation3d/importers: glTF 2.0 first; optional Blender interchange.
- animation3d/renderer: Blender headless adapter initially, behind a replaceable renderer interface.
- ai/prompts: prompt templates and typed intent compiler.
- ai/validation: schema, token budget, bounds, capability, rights and path validation.
- ai/plans: previewable edit plans with provenance and approval.
- integrations/youtube and integrations/instagram: official APIs only.

## Feature design

### Editable creator templates
Templates are editable recipes, not copied platform files. A manifest defines sequence profile, track layout, clip placeholders, transitions, title/caption styles, effect parameters, audio slots, motion-graphic references, required fonts/assets and license metadata. Categories include Shorts/Reels, vlog, gaming, fitness, product promo, podcast clips, cinematic intro/outro and explainers. Users can import their own templates. Build an original starter pack and a compatibility layer for user-provided assets.

### Video background removal
Pipeline: decode/proxy, segmentation, temporal mask stabilization, matting/edge refinement, optional spill suppression, transparent RGBA or alpha video, then replacement/composite. Support CPU fallback and optional GPU acceleration. Acceptance includes edge quality, temporal flicker, soft-edge/hair samples, cancellation and source-preservation tests.

### Voice and SFX
Separate measurable functions:
- voice enhancement: EQ, de-reverb where available, denoise, compression, de-essing and loudness normalization;
- voice isolation: speech/music/noise stem separation with explicit quality/runtime trade-offs;
- SFX catalog: UI/clicks, whooshes, risers, impacts, hits, transitions, ambience, nature, crowd, machinery, foley, alerts, cinematic and gaming;
- timeline placement: waveform preview, trim, fades, gain, ducking, beat markers and sync-to-cut suggestions.

Do not claim isolation is lossless. Provide A/B preview and preserve original audio.

### 3D animation engine
Build a focused motion-graphics engine, not a full DCC replacement. Use glTF 2.0 as the primary interchange format for meshes, materials, cameras and animation clips. Start with Blender headless as a robust scene authoring/render adapter, behind an engine-neutral scene/timeline contract. Support primitives and imported objects, transforms, cameras, lights, materials, keyframes, easing/interpolation, parenting, text/extrusion where supported, and render-to-sequence/video. Advanced particles and simulation can follow after the core is validated.

### Prompt compiler and validators
Natural-language requests compile into a typed AnimationPlan or EditPlan. Never execute arbitrary Python, shell commands, FFmpeg expressions or model-generated scripts. Validation stages:
1. parse and schema validation;
2. token/context budget validation for input and output, including reserved system budget;
3. semantic validation: known object IDs, tracks, frame ranges, units and finite numbers;
4. capability validation: model, renderer, codec, filters and CPU/GPU support;
5. asset-rights and path validation;
6. deterministic render-graph compilation and dry-run;
7. preview and explicit user approval;
8. execution with progress, cancellation, logs and output verification.

Reject unknown fields, unsafe paths, unsupported operations, out-of-range values, unbounded loops, arbitrary code and unlicensed assets. Persist prompt, normalized plan, validation results, tool versions and approval state.

## Phase roadmap and PR gates

### Phase 0 — Architecture (this PR)
Document module boundaries, rights policy, phase gates and acceptance strategy. No runtime feature claims.

### Phase 1 — Asset catalog and template foundation
Manifest schema, local asset browser/import, license/provenance records, search/filter, template loader, original starter templates and preview thumbnails. Tests: malformed manifest, path traversal, duplicate IDs, missing assets, license metadata and project portability.

### Phase 2 — SFX and audio workflow
SFX catalog and placement, audio preview, fades/gain/ducking, voice enhancement adapter interface and first supported backend. Tests: source preservation, clipping/loudness, cancellation, offline/missing-model behavior and deterministic mock adapters.

### Phase 3 — Voice isolation and background removal
Pluggable stem separation and segmentation/matting adapters, mask preview, temporal stabilization and background replacement. Tests: missing model behavior, alpha bounds, frame consistency, A/B output, memory limits and CPU fallback. Review model licenses before distribution.

### Phase 4 — Creator templates and motion graphics
Template instantiation into the canonical timeline, caption/title animations, reusable transitions and creator workflow presets. Tests: template round-trip, missing-font fallback, timeline determinism, preview/export parity and rights metadata.

### Phase 5 — 3D scene and animation foundation
Scene schema, glTF import, transforms, cameras, lights, materials, keyframe tracks, interpolation and Blender adapter. Tests: scene serialization, glTF fixtures, deterministic frame sampling, renderer capability errors and headless render smoke tests.

### Phase 6 — Prompt-to-animation and prompt-to-edit
Prompt compiler, token validator, typed plan schema, semantic/capability/rights validators, preview and approval. Tests: adversarial prompts, malformed plans, budget boundaries, unknown IDs, invalid frames and no execution before approval.

### Phase 7 — Platform workflow adapters
Official YouTube and Instagram adapters only for currently supported account types, scopes and API capabilities. Support user-owned media import, metadata preparation and permitted publishing. No scraping of platform libraries or downloading other creators' audio/templates. Tests use mocked APIs; live tests require opt-in.

### Phase 8 — Performance, packaging and release
Profile CPU/GPU/memory, package optional runtimes, validate security and licenses, add migration/recovery tests, run full OS/Python CI and publish a capability matrix.

## Mandatory PR execution protocol

For each phase:
1. Create a dedicated branch from latest main.
2. Open one scoped PR with acceptance criteria and non-goals.
3. Implement only that phase's deliverables.
4. Run formatting, lint, unit tests and relevant integration tests.
5. Inspect every failed job and its logs; fix root cause, push and rerun.
6. Verify the latest successful run is attached to the exact PR head SHA.
7. Review diff, security, license/provenance, compatibility and migration behavior.
8. Merge only when required checks pass and review is clean.
9. Verify the merge commit on main before beginning the next phase.

A green CI run on an earlier commit does not validate a later commit. A skipped integration test is reported as skipped, not passed. Do not proceed when required checks are missing or inconclusive.

## Initial GitHub research leads (not approved dependencies)

- https://github.com/FireS0ldier/motion-video-studio — documents generated deterministic SFX and asset/license separation; inspect actual license and code before reuse.
- https://kenney.nl/assets — candidate CC0 packs; verify the exact pack's current license and retain its license file.
- https://opengameart.org/ — SFX discovery source; individual assets can have different licenses.
- https://github.com/connorodea/video-studio/blob/08e874b712df0aee88784951e64b797164d922a1/docs/EFFECTS.md — example of separating template/effect manifests from asset packs; do not assume assets are reusable.
- https://github.com/mrdoob/three.js — candidate real-time viewport library; evaluate Python desktop embedding and packaging.
- https://github.com/blender/blender — candidate headless 3D backend; review GPL distribution implications before bundling.
- https://github.com/KhronosGroup/glTF — preferred interoperable 3D asset format.

These are research leads, not a license audit or permission to copy code/assets. Review dependencies and every asset license before adoption.

## Architecture acceptance criteria

- Phase boundaries and modules are documented.
- Rights-aware asset ingestion is mandatory.
- Prompt output is typed, bounded and validated before execution.
- 3D uses a portable scene contract and replaceable renderer adapter.
- Every phase has measurable tests and an independent PR gate.
- No feature is described as implemented until code, tests and CI verify it.

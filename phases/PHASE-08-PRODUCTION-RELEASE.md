# Phase 08 – Quality, Packaging & Release

## Goal

Turn the completed application into a reliable, installable and maintainable product.

## Scope

1. Unit, integration, UI, regression and end-to-end test suites.
2. Performance profiling for timeline interaction, preview, AI jobs and rendering.
3. Memory, cache and temporary-file lifecycle management.
4. Security review for file handling, subprocesses, OAuth and plugin loading.
5. Dependency pinning, license inventory and software bill of materials.
6. Windows packaging and installer.
7. Optional GPU capability detection and tested CPU fallback.
8. CI workflows for linting, type checks, tests and build verification.
9. Versioning, changelog and signed release artifacts where available.
10. Crash diagnostics and opt-in anonymized reporting design.
11. User guide, developer guide, troubleshooting and release notes.
12. Backup, recovery and upgrade migration verification.

## Proposed package areas

- `tests/unit/`
- `tests/integration/`
- `tests/ui/`
- `tests/e2e/`
- `scripts/build/`
- `.github/workflows/`
- `docs/user-guide/`
- `docs/developer-guide/`
- `release/`

## Quality gates

- Static checks and formatting pass.
- Critical workflows have automated regression coverage.
- No secrets are present in source, logs or release artifacts.
- Application can install and launch on a clean supported Windows environment.
- Project files migrate safely between supported schema versions.
- Render outputs pass media-stream and metadata validation.
- Optional integrations fail gracefully when unavailable.
- Third-party licenses and model redistribution rights are reviewed.

## Release process

1. Freeze the release scope.
2. Run the full test matrix.
3. Build clean artifacts from a tagged commit.
4. Verify installer and upgrade paths on clean machines.
5. Generate checksums and release notes.
6. Publish a versioned GitHub release.
7. Document known limitations and rollback guidance.

## Acceptance criteria

- Clean install, launch, project creation, edit, save, reopen and export all work.
- Test suite passes on the supported platform matrix.
- CPU-only operation remains available for features that support it.
- GPU acceleration is enabled only after capability checks.
- Crash recovery and project backup are verified.
- Release artifacts are reproducible from documented steps.
- User and developer documentation matches the released behavior.

## Exit gate

The project is production-ready only when all mandatory quality gates pass. Any unsupported features or known defects must be documented; a phase being planned or code being merged is not proof of production readiness.

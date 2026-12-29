# Extension Phase 1 — Asset Catalog & Template Foundation

Status: implementation PR in progress.

## Goal

Establish a reusable, local-first catalog for creator-owned and licensed assets and a versioned, editable template manifest. This is an additive creator-workstation extension; it does not replace or silently renumber the repository's original eight phases.

## Implemented in this phase

- AssetRecord: versioned metadata for source, author, license identifier/URL, attribution, allowed uses, rights-review state and SHA-256.
- AssetCatalog.import_file: copies a user-selected file into a managed local catalog, calculates SHA-256, writes metadata atomically and never changes the source.
- AssetCatalog.get: validates the record, managed path and checksum before returning it.
- TemplateManifest: validated template ID, category, sequence dimensions, rational FPS, tags and referenced asset IDs.
- TemplateStore: atomic JSON persistence, round-trip loading and optional asset-reference validation.

## Rights policy

- Every imported asset must include a license identifier. Use creator-owned or user-owned only when that is accurate.
- New external assets default to review_required; they are not distribution-ready until a human verifies the exact license and use restrictions.
- Keep attribution and license URL where applicable.
- Never scrape or bundle proprietary CapCut, Instagram or YouTube media/templates. Templates are editable recipes; platform look-alikes must be original or user-authored.

## Acceptance tests

- Import copies bytes and preserves the source.
- Metadata and checksum round-trip.
- Tampered or missing asset files are rejected.
- Invalid IDs and path traversal are rejected.
- Missing template asset references are rejected when a catalog is configured.
- Invalid dimensions, FPS and duplicate asset references are rejected.
- Template manifests round-trip through JSON.

## Deferred

Template browser UI, bundled starter packs, thumbnail generation, template-to-timeline instantiation, license text ingestion and full media-type-specific validation are separate follow-up deliverables. This phase does not claim that templates are already available in the desktop UI.

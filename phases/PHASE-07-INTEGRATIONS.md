# Phase 07 – DaVinci Resolve & YouTube Integrations

## Goal

Connect the editor to supported external workflows without coupling the core application to a single host or online service.

## Scope

### DaVinci Resolve adapter

1. Detect Resolve installation and running state.
2. Check scripting availability and supported version/capabilities.
3. Connect to the active project where supported.
4. Import media and transfer supported timeline structures.
5. Map supported clips, tracks, markers, titles and effects.
6. Provide an interchange-file fallback for unsupported operations.
7. Submit render jobs and monitor status where the installed Resolve API permits.
8. Report unsupported mappings and require user action when necessary.

### YouTube integration

1. Google OAuth 2.0 authorization with minimum required scopes.
2. Secure refresh-token storage using OS credential protection where available.
3. Channel/account selection.
4. Resumable upload with progress and retry.
5. Title, description, tags, category and privacy metadata.
6. Thumbnail upload and playlist selection.
7. Scheduled publishing when supported by the API and account.
8. Upload status, quota-aware errors and recovery.

## Proposed package areas

- `integrations/hosts/base.py`: host adapter contract.
- `integrations/hosts/davinci_resolve/`: Resolve implementation.
- `integrations/interchange/`: supported project/timeline exchange.
- `integrations/youtube/oauth.py`
- `integrations/youtube/upload.py`
- `integrations/youtube/metadata.py`
- `integrations/youtube/publishing.py`

## Security and compatibility

- Do not embed client secrets or tokens in source code.
- Use official APIs and respect their permissions, quotas and terms.
- Keep host-specific dependencies optional.
- Never claim an operation succeeded until the external host/API confirms it.
- Validate file paths, upload metadata and external responses.
- Provide clear mapping reports for unsupported Resolve features.

## Deliverables

- Resolve capability detector and adapter.
- Timeline transfer workflow with mapping report.
- OAuth connect/disconnect flow.
- Resumable upload manager.
- Metadata and thumbnail publishing UI.
- Integration logs and troubleshooting documentation.

## Acceptance criteria

- Resolve integration gracefully handles missing, unsupported or unavailable Resolve installations.
- Timeline transfer reports supported, converted and unsupported elements.
- OAuth tokens are not logged or committed.
- Upload can recover from supported transient failures.
- Upload status reflects confirmed API responses.
- Integration tests use mocked APIs and an opt-in test account for end-to-end verification.

## Exit gate

Phase 08 release candidates must pass integration, security and compatibility tests with optional integrations both enabled and disabled.

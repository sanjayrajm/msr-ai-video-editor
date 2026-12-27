# Phase 01 – Foundation & Application Core

## Goal

Create a reliable, runnable desktop application foundation. This phase establishes conventions and interfaces used by all later phases; it does not implement the full editor.

## Scope

1. Repository conventions, Python package layout and dependency management.
2. PySide6 application entry point, main window, navigation and dark theme foundation.
3. Configuration loading with defaults, validation and user-level overrides.
4. Structured logging, exception handling and crash-safe startup/shutdown.
5. SQLite database initialization and schema migration mechanism.
6. Project create, open, save, close and recent-project metadata.
7. Autosave foundation, backup rotation and recovery detection.
8. Environment diagnostics for Python, FFmpeg availability, CPU, memory and GPU presence.
9. Application event bus and dependency/service registration.
10. Basic settings screen and About screen.

## Proposed package areas

- `app/`: bootstrap, lifecycle and entry point.
- `core/config/`: typed configuration and settings.
- `core/logging/`: structured rotating logs.
- `core/events/`: application events.
- `core/exceptions/`: domain and application errors.
- `project/`: project model, manager, serializer and recovery.
- `storage/database/`: connection, migrations and repositories.
- `ui/shell/`: main window, navigation and shared theme.
- `system/`: environment and hardware diagnostics.

## Key interfaces

- `ApplicationBootstrap.start() / shutdown()`
- `ProjectService.create() / open() / save() / close()`
- `ProjectRepository.get() / insert() / update()`
- `SettingsService.load() / update()`
- `DiagnosticsService.inspect_environment()`

Keep UI code thin: UI actions call services; services own business rules and persistence.

## Project format

Define a versioned project manifest containing project ID, name, schema version, creation/update timestamps, frame rate, resolution, media references and timeline placeholder. Use relative paths where safe and support explicit relinking for moved media. Never store large media binaries in SQLite.

## Deliverables

- Runnable application shell.
- Validated configuration and example configuration.
- SQLite database and first migration.
- Project create/open/save workflow.
- Logging and diagnostic report.
- Developer setup instructions.
- Unit tests for configuration, project serialization and persistence.

## Acceptance criteria

- App starts from a clean environment with documented setup.
- User can create, save, close and reopen a project.
- Invalid project files produce actionable errors without crashing.
- Database migrations can initialize a new database.
- Autosave and recovery metadata survive application restart.
- Logs contain actionable errors and do not expose secrets.
- Core tests pass on supported Windows and development platforms.

## Exit gate

Do not begin Phase 02 implementation until the application shell, project persistence, migrations and diagnostic checks pass.

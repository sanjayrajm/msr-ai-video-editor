"""Ordered, idempotent SQLite schema migrations."""
from storage.database.connection import Database

MIGRATIONS: dict[int, str] = {
    1: """
    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, file_path TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS app_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
    2: """
    CREATE TABLE IF NOT EXISTS media_assets (
        id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        original_path TEXT NOT NULL, fingerprint TEXT NOT NULL, media_type TEXT NOT NULL,
        metadata_json TEXT NOT NULL, import_status TEXT NOT NULL DEFAULT 'ready',
        thumbnail_path TEXT, waveform_path TEXT, proxy_path TEXT, last_verified_at TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_media_project ON media_assets(project_id);
    CREATE INDEX IF NOT EXISTS idx_media_fingerprint ON media_assets(fingerprint);
    """
}

def migrate(database: Database) -> None:
    connection=database.connection
    connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
    applied={row["version"] for row in connection.execute("SELECT version FROM schema_migrations")}
    for version,sql in sorted(MIGRATIONS.items()):
        if version in applied: continue
        with connection:
            connection.executescript(sql)
            connection.execute("INSERT INTO schema_migrations(version) VALUES (?)",(version,))

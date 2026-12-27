"""Ordered, idempotent SQLite schema migrations."""
from storage.database.connection import Database

MIGRATIONS: dict[int, str] = {
    1: """
    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        file_path TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS app_metadata (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """
}


def migrate(database: Database) -> None:
    connection = database.connection
    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations "
        "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    applied = {row["version"] for row in connection.execute("SELECT version FROM schema_migrations")}
    for version, sql in sorted(MIGRATIONS.items()):
        if version in applied:
            continue
        with connection:
            connection.executescript(sql)
            connection.execute("INSERT INTO schema_migrations(version) VALUES (?)", (version,))

from storage.database.connection import Database
from storage.database.migrations import migrate

def test_media_assets_migration_and_repository(tmp_path):
    db = Database(tmp_path / "test.sqlite3")
    migrate(db)
    cols = {row["name"] for row in db.connection.execute("PRAGMA table_info(media_assets)")}
    assert {"id", "project_id", "fingerprint", "metadata_json", "proxy_path"} <= cols
    versions = {row["version"] for row in db.connection.execute("SELECT version FROM schema_migrations")}
    assert versions == {1, 2}
    db.close()

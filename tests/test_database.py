from storage.database.connection import Database
from storage.database.migrations import migrate

def test_migrations_are_repeatable(tmp_path):
    database=Database(tmp_path/"test.sqlite3")
    migrate(database); migrate(database)
    rows=database.connection.execute("SELECT version FROM schema_migrations").fetchall()
    assert [row["version"] for row in rows]==[1,2]
    database.close()

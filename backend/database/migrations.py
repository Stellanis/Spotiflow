from datetime import datetime, timezone


MIGRATIONS = []


def migration(version):
    def register(func):
        MIGRATIONS.append((version, func))
        return func

    return register


def _now():
    return datetime.now(timezone.utc).isoformat()


def _columns(cursor, table):
    cursor.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cursor.fetchall()}


def _add_column(cursor, table, column, definition):
    if column not in _columns(cursor, table):
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _normalize(value):
    return " ".join((value or "").strip().lower().split())


@migration("2026-05-22-001-platform-columns")
def add_platform_columns(cursor):
    _add_column(cursor, "jobs", "parent_job_id", "INTEGER")
    _add_column(cursor, "jobs", "priority", "INTEGER DEFAULT 0")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_parent ON jobs(parent_job_id)")

    _add_column(cursor, "downloads", "normalized_artist", "TEXT")
    _add_column(cursor, "downloads", "normalized_title", "TEXT")
    _add_column(cursor, "downloads", "normalized_album", "TEXT")
    cursor.execute(
        """
        UPDATE downloads
        SET
            normalized_artist = lower(trim(coalesce(artist, ''))),
            normalized_title = lower(trim(coalesce(title, ''))),
            normalized_album = lower(trim(coalesce(album, '')))
        WHERE normalized_artist IS NULL OR normalized_title IS NULL OR normalized_album IS NULL
        """
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_downloads_normalized_track ON downloads(normalized_artist, normalized_title, normalized_album, status)")


@migration("2026-05-22-002-insight-snapshots")
def add_insight_snapshots(cursor):
    _add_column(cursor, "listening_sessions", "label", "TEXT")
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS insight_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            range_key TEXT NOT NULL,
            payload TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(username, range_key)
        )
        """
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_insight_snapshots_user_range ON insight_snapshots(username, range_key)")


def run_migrations(conn):
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )
    cursor.execute("SELECT version FROM schema_migrations")
    applied = {row[0] for row in cursor.fetchall()}
    for version, func in MIGRATIONS:
        if version in applied:
            continue
        func(cursor)
        cursor.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
            (version, _now()),
        )
    conn.commit()

"""SQLite initialization and transactional upgrades of the on-device history."""

import sqlite3
import time

SCHEMA_VERSION = 2
BUSY_TIMEOUT_SECONDS = 15


def _enable_wal(conn: sqlite3.Connection) -> None:
    # Switching journal modes on first open can return BUSY without invoking
    # SQLite's busy handler. Never retry a migration or a different failure.
    deadline = time.monotonic() + BUSY_TIMEOUT_SECONDS
    delay = 0.01
    while True:
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            return
        except sqlite3.OperationalError as exc:
            if getattr(exc, "sqlite_errorcode", None) != sqlite3.SQLITE_BUSY:
                raise
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise
            time.sleep(min(delay, remaining))
            delay = min(delay * 2, 0.1)


def initialize(conn: sqlite3.Connection) -> None:
    _enable_wal(conn)
    # Read the version after waiting for any other writer's migration.
    conn.execute("BEGIN IMMEDIATE")
    version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if version > SCHEMA_VERSION:
        raise RuntimeError("unsupported_database_version")
    if version < 1:
        # Preserve the exact sqlite_master text recorded for the v1 table.
        conn.execute(
            """
                    CREATE TABLE IF NOT EXISTS jobs (
                        job_id TEXT PRIMARY KEY,
                        original_name TEXT NOT NULL,
                        output_name TEXT,
                        profile_id TEXT NOT NULL,
                        status TEXT NOT NULL,
                        progress REAL,
                        stage TEXT NOT NULL DEFAULT 'queued',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        elapsed_seconds REAL NOT NULL DEFAULT 0,
                        eta_seconds REAL,
                        output_relpath TEXT,
                        output_bytes INTEGER NOT NULL DEFAULT 0,
                        error_code TEXT,
                        error_message TEXT
                    )
                    """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC)")
        conn.execute("PRAGMA user_version = 1")
        version = 1
    if version < 2:
        conn.execute("ALTER TABLE jobs ADD COLUMN job_type TEXT NOT NULL DEFAULT 'convert'")
        conn.execute("ALTER TABLE jobs ADD COLUMN provider TEXT NOT NULL DEFAULT 'local'")
        conn.execute("ALTER TABLE jobs ADD COLUMN job_metadata_json TEXT")
        conn.execute("ALTER TABLE jobs ADD COLUMN result_metadata_json TEXT")
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_jobs_created_job ON jobs(created_at DESC, job_id DESC)"
    )
    conn.commit()

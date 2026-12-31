from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class HistoryDatabase:
    """Small SQLite repository with a versioned schema and short-lived connections."""

    SCHEMA_VERSION = 2

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        return conn

    @contextmanager
    def connection(self):
        conn = self.connect()
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self) -> None:
        with self._lock, self.connection() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            version = int(conn.execute("PRAGMA user_version").fetchone()[0])
            if version > self.SCHEMA_VERSION:
                raise RuntimeError("unsupported_database_version")
            conn.execute("BEGIN IMMEDIATE")
            if version < 1:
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
                conn.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_created_job ON jobs(created_at DESC, job_id DESC)"
            )
            conn.commit()

    def upsert_job(self, job: dict[str, Any]) -> None:
        columns = (
            "job_id",
            "original_name",
            "output_name",
            "profile_id",
            "status",
            "progress",
            "stage",
            "created_at",
            "updated_at",
            "elapsed_seconds",
            "eta_seconds",
            "output_relpath",
            "output_bytes",
            "error_code",
            "error_message",
            "job_type",
            "provider",
            "job_metadata_json",
            "result_metadata_json",
        )
        values = [
            json.dumps(job.get("job_metadata"), ensure_ascii=False, separators=(",", ":"))
            if key == "job_metadata_json" and job.get("job_metadata") is not None
            else json.dumps(job.get("result_metadata"), ensure_ascii=False, separators=(",", ":"))
            if key == "result_metadata_json" and job.get("result_metadata") is not None
            else (
                job.get(key)
                if job.get(key) is not None
                else ("convert" if key == "job_type" else "local" if key == "provider" else None)
            )
            for key in columns
        ]
        sql = """INSERT INTO jobs (job_id, original_name, output_name, profile_id, status, progress, stage, created_at, updated_at, elapsed_seconds, eta_seconds, output_relpath, output_bytes, error_code, error_message, job_type, provider, job_metadata_json, result_metadata_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
            original_name=excluded.original_name,
            output_name=excluded.output_name,
            profile_id=excluded.profile_id,
            status=excluded.status,
            progress=excluded.progress,
            stage=excluded.stage,
            created_at=excluded.created_at,
            updated_at=excluded.updated_at,
            elapsed_seconds=excluded.elapsed_seconds,
            eta_seconds=excluded.eta_seconds,
            output_relpath=excluded.output_relpath,
            output_bytes=excluded.output_bytes,
            error_code=excluded.error_code,
            error_message=excluded.error_message,
            job_type=excluded.job_type,
            provider=excluded.provider,
            job_metadata_json=excluded.job_metadata_json,
            result_metadata_json=excluded.result_metadata_json"""
        with self._lock, self.connection() as conn:
            conn.execute(sql, values)
            conn.commit()

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self.connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            return self._decode_row(dict(row)) if row else None

    @staticmethod
    def _decode_row(row: dict[str, Any]) -> dict[str, Any]:
        for field, column in (
            ("job_metadata", "job_metadata_json"),
            ("result_metadata", "result_metadata_json"),
        ):
            raw = row.pop(column, None)
            if raw:
                try:
                    parsed = json.loads(raw)
                    row[field] = parsed if isinstance(parsed, dict) else {}
                except (TypeError, json.JSONDecodeError):
                    row[field] = {}
            else:
                row[field] = {}
        return row

    def list_jobs(self, limit: int = 50, before: tuple[str, str] | None = None) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 100))
        with self._lock, self.connection() as conn:
            if before:
                created_at, job_id = before
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE created_at < ? OR (created_at = ? AND job_id < ?) "
                    "ORDER BY created_at DESC, job_id DESC LIMIT ?",
                    (created_at, created_at, job_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC, job_id DESC LIMIT ?", (limit,)
                ).fetchall()
            return [self._decode_row(dict(row)) for row in rows]

    def restore_jobs(self) -> list[dict[str, Any]]:
        with self._lock, self.connection() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
            return [self._decode_row(dict(row)) for row in rows]

    def delete_jobs(self, ids: list[str]) -> None:
        with self._lock, self.connection() as conn:
            conn.executemany("DELETE FROM jobs WHERE job_id = ?", ((key,) for key in ids))

    def delete_job(self, job_id: str) -> None:
        with self._lock, self.connection() as conn:
            conn.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))
            conn.commit()

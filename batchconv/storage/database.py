from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from ..json_input import read_object
from . import schema

# Decode metadata per record. Invalid UTF-8 in a SQLite TEXT value would
# otherwise abort fetchall() before we could recover the remaining history.
_READ_JOBS = """SELECT job_id, original_name, output_name, profile_id, status,
    progress, stage, created_at, updated_at, elapsed_seconds, eta_seconds,
    output_relpath, output_bytes, error_code, error_message, job_type, provider,
    CAST(job_metadata_json AS BLOB) AS job_metadata_json,
    CAST(result_metadata_json AS BLOB) AS result_metadata_json
    FROM jobs"""


class HistoryDatabase:
    """Small SQLite repository with a versioned schema and short-lived connections."""

    SCHEMA_VERSION = schema.SCHEMA_VERSION

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=schema.BUSY_TIMEOUT_SECONDS)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(f"PRAGMA busy_timeout = {schema.BUSY_TIMEOUT_SECONDS * 1000}")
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
            schema.initialize(conn)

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
            row = conn.execute(_READ_JOBS + " WHERE job_id = ?", (job_id,)).fetchone()
            return self._decode_row(dict(row)) if row else None

    @staticmethod
    def _decode_row(row: dict[str, Any]) -> dict[str, Any]:
        for field, column in (
            ("job_metadata", "job_metadata_json"),
            ("result_metadata", "result_metadata_json"),
        ):
            raw = row.pop(column, None)
            if raw is None:  # Older databases have no metadata columns before migration.
                row[field] = {}
                continue
            try:
                # The SQLite value is already in memory. Apply the same strict
                # JSON rules as the API without imposing an upload size limit.
                row[field] = read_object(raw, len(raw))
            except ValueError:
                row[field] = {}
                if field == "job_metadata":
                    row["_invalid_job_metadata"] = True
        return row

    def list_jobs(self, limit: int = 50, before: tuple[str, str] | None = None) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 100))
        with self._lock, self.connection() as conn:
            if before:
                created_at, job_id = before
                rows = conn.execute(
                    _READ_JOBS + " WHERE created_at < ? OR (created_at = ? AND job_id < ?) "
                    "ORDER BY created_at DESC, job_id DESC LIMIT ?",
                    (created_at, created_at, job_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    _READ_JOBS + " ORDER BY created_at DESC, job_id DESC LIMIT ?", (limit,)
                ).fetchall()
            return [self._decode_row(dict(row)) for row in rows]

    def restore_jobs(self) -> list[dict[str, Any]]:
        with self._lock, self.connection() as conn:
            rows = conn.execute(_READ_JOBS + " ORDER BY created_at DESC").fetchall()
            return [self._decode_row(dict(row)) for row in rows]

    def delete_jobs(self, ids: list[str]) -> None:
        with self._lock, self.connection() as conn:
            conn.executemany("DELETE FROM jobs WHERE job_id = ?", ((key,) for key in ids))

    def delete_job(self, job_id: str) -> None:
        with self._lock, self.connection() as conn:
            conn.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))
            conn.commit()

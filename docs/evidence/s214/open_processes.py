"""Exercise SQLite opening, upgrading and writing with four independent interpreters.

Run from the project root with PYTHONPATH=. Only synthetic private data is used.
This checks the repository, not concurrent ownership of a running job queue.
"""

import json
import multiprocessing
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from batchconv.storage.database import HistoryDatabase

WORKERS = 4
ROUNDS = 20


def prepare(paths, schema):
    # Build the v1 fixture from the pre-refactor schema, without using the
    # migration we are testing. The v2 ALTERs append four fields to its SQL.
    v1, suffix = schema["jobs"].split(", job_type ", 1)
    assert "result_metadata_json" in suffix
    for path, version in paths:
        if not version:
            continue
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute(v1 + ")" if version == 1 else schema["jobs"])
            conn.execute(schema["idx_jobs_created_at"])
            if version == 2:
                conn.execute(schema["idx_jobs_created_job"])
            conn.execute(f"PRAGMA user_version = {version}")
            conn.execute(
                """INSERT INTO jobs (job_id, original_name, profile_id, status, created_at, updated_at)
                   VALUES ('old', 'история 🦊.png', 'image_to_png', 'completed', '0', '0')"""
            )


def worker(paths, gate, number):
    for path, _ in paths:
        gate.wait(timeout=40)
        db = HistoryDatabase(path)
        with db.connection() as conn:
            conn.execute(
                """INSERT INTO jobs (job_id, original_name, profile_id, status, created_at, updated_at)
                   VALUES (?, ?, 'image_to_png', 'completed', '1', '1')""",
                (str(number), f"фото {number}.png"),
            )


def verify(path, version, schema):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
        assert dict(conn.execute("SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL")) == schema
        expected = {str(i): f"фото {i}.png" for i in range(WORKERS)}
        if version:
            expected["old"] = "история 🦊.png"
        rows = list(conn.execute("SELECT job_id, original_name, job_type, provider FROM jobs"))
        assert all(row[2:] == ("convert", "local") for row in rows)
        assert {row[0]: row[1] for row in rows} == expected


def run():
    schema = dict(json.loads(Path("tests/contracts/api.json").read_text())["schema"])
    with tempfile.TemporaryDirectory() as folder:
        paths = [(Path(folder) / f"{i}-{v}.db", v) for i in range(ROUNDS) for v in (0, 1, 2)]
        prepare(paths, schema)
        context = multiprocessing.get_context("spawn")
        gate = context.Barrier(WORKERS)
        workers = [context.Process(target=worker, args=(paths, gate, i)) for i in range(WORKERS)]
        for process in workers:
            process.start()
        for process in workers:
            process.join(timeout=120)
            assert process.exitcode == 0, process.exitcode
        for path, version in paths:
            verify(path, version, schema)
    print(
        json.dumps(
            {
                "processes": WORKERS,
                "per_version": ROUNDS,
                "writes": len(paths) * WORKERS,
                "original_rows": 2 * ROUNDS,
                "integrity_checks": len(paths),
            }
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    run()

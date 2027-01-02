import sqlite3
from unittest.mock import Mock

import pytest

from batchconv.database import HistoryDatabase
from batchconv.storage import schema


def test_database_upsert_and_history_are_persistent(tmp_path):
    db_path = tmp_path / "history.sqlite3"
    db = HistoryDatabase(db_path)
    row = {
        "job_id": "a" * 32,
        "original_name": "photo.png",
        "output_name": "photo.jpg",
        "profile_id": "image_to_jpeg",
        "status": "completed",
        "progress": 100,
        "stage": "completed",
        "created_at": "2026-12-23T12:00:00+00:00",
        "updated_at": "2026-12-23T12:00:01+00:00",
        "elapsed_seconds": 1,
        "eta_seconds": 0,
        "output_relpath": "results/one.jpg",
        "output_bytes": 123,
        "error_code": None,
        "error_message": None,
    }
    db.upsert_job(row)
    assert db.get_job(row["job_id"])["output_name"] == "photo.jpg"
    assert len(db.list_jobs(limit=10)) == 1

    db_again = HistoryDatabase(db_path)
    assert db_again.get_job(row["job_id"])["status"] == "completed"


def test_history_cursor_is_stable_when_timestamps_are_equal(tmp_path):
    db = HistoryDatabase(tmp_path / "history.sqlite3")
    created_at = "2026-12-23T12:00:00+00:00"
    for suffix in ("a", "b", "c"):
        db.upsert_job(
            {
                "job_id": suffix * 32,
                "original_name": f"{suffix}.png",
                "output_name": f"{suffix}.jpg",
                "profile_id": "image_to_jpeg",
                "status": "completed",
                "progress": 100,
                "stage": "completed",
                "created_at": created_at,
                "updated_at": created_at,
                "elapsed_seconds": 1,
                "eta_seconds": 0,
                "output_relpath": f"results/{suffix}.jpg",
                "output_bytes": 10,
                "error_code": None,
                "error_message": None,
            }
        )
    first_page = db.list_jobs(limit=2)
    assert [item["job_id"][0] for item in first_page] == ["c", "b"]
    next_page = db.list_jobs(limit=2, before=(first_page[-1]["created_at"], first_page[-1]["job_id"]))
    assert [item["job_id"][0] for item in next_page] == ["a"]


def test_two_openers_do_not_apply_the_same_migration_twice(tmp_path):
    """The first process may finish a migration while another is waiting to write."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    waiting, resume = Event(), Event()

    class DelayedOpen(HistoryDatabase):
        def connect(self):
            conn = super().connect()

            def before_statement(sql):
                if sql == "BEGIN IMMEDIATE":
                    waiting.set()
                    resume.wait(10)

            conn.set_trace_callback(before_statement)
            return conn

    path = tmp_path / "history.sqlite3"
    with ThreadPoolExecutor(max_workers=1) as pool:
        opened = pool.submit(DelayedOpen, path)
        try:
            assert waiting.wait(5)
            other = HistoryDatabase(path)
            with other.connection() as conn:
                conn.execute(
                    """INSERT INTO jobs (job_id, original_name, profile_id, status, created_at, updated_at)
                       VALUES ('new', 'Файл.png', 'image_to_png', 'completed', 'start', 'end')"""
                )
        finally:
            resume.set()
        database = opened.result(timeout=10)
    assert database.get_job("new")["original_name"] == "Файл.png"
    with database.connection() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_first_open_retries_only_the_busy_journal_switch(monkeypatch):
    busy = sqlite3.OperationalError("busy")
    busy.sqlite_errorcode = sqlite3.SQLITE_BUSY
    conn = Mock()
    conn.execute.side_effect = [busy, busy, None]
    clock = Mock()
    clock.monotonic.return_value = 0
    monkeypatch.setattr(schema, "time", clock)
    schema._enable_wal(conn)
    assert clock.sleep.call_count == 2
    assert [c.args for c in conn.execute.call_args_list] == [("PRAGMA journal_mode = WAL",)] * 3


@pytest.mark.parametrize("code", [sqlite3.SQLITE_BUSY, sqlite3.SQLITE_IOERR, None])
def test_first_open_propagates_expired_busy_and_other_failures(monkeypatch, code):
    problem = sqlite3.OperationalError("journal unavailable")
    if code is not None:
        problem.sqlite_errorcode = code
    conn = Mock()
    conn.execute.side_effect = problem
    clock = Mock()
    clock.monotonic.side_effect = [0, schema.BUSY_TIMEOUT_SECONDS] if code == sqlite3.SQLITE_BUSY else [0]
    monkeypatch.setattr(schema, "time", clock)
    with pytest.raises(sqlite3.OperationalError) as error:
        schema._enable_wal(conn)
    assert error.value is problem
    conn.execute.assert_called_once_with("PRAGMA journal_mode = WAL")
    clock.sleep.assert_not_called()


def test_migrated_history_reads_unicode_metadata_without_optional_v1_columns(tmp_path):
    path = tmp_path / "history.sqlite3"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE jobs(job_id TEXT PRIMARY KEY, created_at TEXT, original_name TEXT)")
        conn.execute("INSERT INTO jobs VALUES ('a', 'date', 'Лето 🦊.mp4')")
        conn.execute("PRAGMA user_version=1")
    conn.close()
    db = HistoryDatabase(path)
    with db.connection() as conn:
        conn.execute(
            "UPDATE jobs SET job_metadata_json = ?, result_metadata_json = ? WHERE job_id = 'a'",
            ('{"язык":"русский"}', '{"файл":"Клип 🦊.mp4"}'),
        )
    reopened = HistoryDatabase(path)
    saved = reopened.get_job("a")
    assert saved["original_name"] == "Лето 🦊.mp4"
    assert saved["job_metadata"] == {"язык": "русский"}
    assert saved["result_metadata"] == {"файл": "Клип 🦊.mp4"}
    assert (
        reopened.list_jobs() == reopened.list_jobs(before=("date", "b")) == reopened.restore_jobs() == [saved]
    )

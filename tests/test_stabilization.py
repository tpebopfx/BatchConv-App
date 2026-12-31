"""Regression coverage for findings KI-20 through KI-25, on private synthetic data."""

import io
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from PIL import Image

from batchconv.api import create_app
from batchconv.database import HistoryDatabase
from batchconv.formats import FormatRegistry
from batchconv.settings import Settings

buf = io.BytesIO()
Image.new("RGB", (21, 26), "orange").save(buf, "PNG")
pic = buf.getvalue()


class DB(HistoryDatabase):
    cap = 0

    def connect(self):
        c = super().connect()
        if self.cap:
            assert c.execute(f"PRAGMA max_page_count={self.cap}").fetchone()[0] == self.cap
        return c


@contextmanager
def session(base, db=None):
    cfg = Settings.for_desktop(base)
    app = create_app(cfg, registry=FormatRegistry(ffmpeg_path=str(base / "absent")), database=db)
    c = app.test_client()
    c.environ_base["HTTP_X_APP_TOKEN"] = app.config["APP_TOKEN"]
    manager = app.extensions["batchconv_manager"]
    try:
        yield c, manager, app.extensions.get("batchconv_service")
    finally:
        manager.close()


def send(c, key, name="sample.png", data=pic):
    return c.post(
        "/api/jobs",
        data={"profile_id": "image_to_png", "file": (io.BytesIO(data), name)},
        headers={"Idempotency-Key": key},
    )


def finish(m, j):
    for _ in range(600):
        row = m.status(j)
        if row and row["status"] in m.TERMINAL:
            return row
        time.sleep(0.01)
    raise TimeoutError


def job(c, m, key, name="sample.png"):
    r = send(c, key, name)
    assert r.status_code == 202, r.json
    j = r.json["job_id"]
    assert finish(m, j)["status"] == "completed"
    return j


@pytest.mark.parametrize("damage", ["empty", "truncated", "same_size", "missing"])
def test_result_integrity_survives_restart(tmp_path, damage):
    with session(tmp_path) as (c, m, _):
        key = job(c, m, "damage")
        path = m.get_output(key)[0]
        body = path.read_bytes()
        url = f"/api/jobs/{key}/result"
        assert c.get(url).data == body
    with session(tmp_path) as (c, m, _):
        assert c.get(url).data == body
        if damage == "missing":
            path.unlink()
        else:
            path.write_bytes(dict(empty=b"", truncated=body[:8], same_size=b"X" * len(body))[damage])
        for _ in range(2):
            assert not c.get("/api/history").json["items"][0]["result_available"]
            assert c.get(url).status_code == 409
            assert c.post("/api/archives", json={"job_ids": [key]}).json["error"] == "job_result_not_ready"
    with session(tmp_path) as (c, m, _):
        assert m.status(key)["error_code"] == "result_unavailable"
        assert c.get(url).status_code == 409


def test_legacy_result_without_digest_still_checks_size(tmp_path):
    with session(tmp_path) as (c, m, _):
        key = job(c, m, "old")
        path = m.get_output(key)[0]
        row = m.database.get_job(key)
        row["job_metadata"] = {}
        m.database.upsert_job(row)
    with session(tmp_path) as (c, m, _):
        assert m.get_output(key)
        path.write_bytes(b"x")
        assert not m.get_output(key)


@pytest.mark.parametrize("fault", ["sqlite", "rename"])
def test_clear_rolls_back_whole_batch(tmp_path, fault, monkeypatch):
    db = DB(Settings.for_desktop(tmp_path).database_path)
    with session(tmp_path, db) as (c, m, _):
        keys = [job(c, m, str(i)) for i in range(2)]
        paths = [m.get_output(key)[0] for key in keys]
        if fault == "sqlite":
            with db.connection() as conn:
                conn.execute("create table pressure(data blob)")
                conn.execute(
                    "create trigger pressure_delete after delete on jobs when (select count(*) from jobs)=0 begin insert into pressure values(zeroblob(65536)); end"
                )
                db.cap = conn.execute("pragma page_count").fetchone()[0]
        else:
            original = Path.rename

            def deny_second(path, target):
                if path == paths[1]:
                    raise PermissionError("private")
                return original(path, target)

            monkeypatch.setattr(Path, "rename", deny_second)
        res = c.delete("/api/history/terminal")
        db.cap = 0
        assert res.status_code == (507 if fault == "sqlite" else 500)
        assert res.json["error"] == (
            "insufficient_storage" if fault == "sqlite" else "history_cleanup_failed"
        )
        for key in keys:
            assert db.get_job(key) and m.get_output(key)
        with db.connection() as conn:
            conn.execute("drop trigger if exists pressure_delete")
            assert conn.execute("pragma integrity_check").fetchone()[0] == "ok"
        monkeypatch.undo()
        assert c.delete("/api/history/terminal").json["deleted"] == 2
        assert not db.restore_jobs() and not list(m.settings.result_dir.iterdir())


@pytest.mark.parametrize("committed", [False, True])
def test_recover_interrupted_cleanup(tmp_path, committed):
    with session(tmp_path) as (c, m, _):
        key = job(c, m, "cleanup")
        path = m.get_output(key)[0]
        pending = path.rename(path.with_name(path.name + ".deleting"))
        other = pending.with_name("user.png.deleting")
        other.write_bytes(b"safe")
        if committed:
            m.database.delete_job(key)
    with session(tmp_path) as (c, m, _):
        assert bool(m.get_output(key)) == (not committed)
        assert not pending.exists() and other.read_bytes() == b"safe"


def test_cleanup_failed_final_unlink_retried_at_startup(tmp_path, monkeypatch):
    with session(tmp_path) as (c, m, _):
        key = job(c, m, "late")
        path = m.get_output(key)[0]
        pending = path.with_name(path.name + ".deleting")
        unlink = Path.unlink

        def fail_once(p, *args, **kwargs):
            if p == pending:
                raise PermissionError
            return unlink(p, *args, **kwargs)

        with monkeypatch.context() as patcher:
            patcher.setattr(Path, "unlink", fail_once)
            assert c.delete("/api/history/terminal").json["deleted"] == 1
            assert pending.exists() and not path.exists() and m.status(key) is None
    with session(tmp_path) as (c, m, _):
        assert not pending.exists() and not m.all_statuses()


def test_result_changes_while_building_zip(tmp_path, monkeypatch):
    import zipfile

    with session(tmp_path) as (c, m, _):
        key = job(c, m, "during")
        write = zipfile.ZipFile.write

        def change(archive, path, **kwargs):
            path.write_bytes(b"X" * path.stat().st_size)
            return write(archive, path, **kwargs)

        monkeypatch.setattr(zipfile.ZipFile, "write", change)
        assert m.create_archive([key]) == (None, "archive_creation_failed")
        assert not list(m.settings.archive_dir.iterdir())

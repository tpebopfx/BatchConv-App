"""Regression coverage for job, storage and recovery failures on private synthetic data."""

import io
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from unittest.mock import patch

import pytest
from PIL import Image

from batchconv.api import create_app
from batchconv.database import HistoryDatabase
from batchconv.formats import FormatRegistry
from batchconv.jobs import runner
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


def test_shutdown_during_request(tmp_path):
    with session(tmp_path) as (c, m, s):
        gate, proceed = Event(), Event()
        enqueue = m.enqueue

        def defer(*a, **k):
            gate.set()
            assert proceed.wait(10)
            return enqueue(*a, **k)

        with patch.object(m, "enqueue", side_effect=defer), ThreadPoolExecutor(1) as pod:
            response = pod.submit(send, c, "inflight")
            try:
                assert gate.wait(8)
                m.close()
                assert not m._worker.is_alive()
            finally:
                proceed.set()
            r = response.result(timeout=8)
            assert r.status_code == 503 and r.json["error"] == "app_closed"
            assert not m.queue_available()
            assert m.database.list_jobs() == [] and not list(m.settings.work_dir.iterdir())
            assert send(c, "again").status_code == 503


def test_cancelled_waiting(tmp_path):
    with session(tmp_path) as (c, m, s):
        gate, proceed = Event(), Event()
        convert = runner.convert_image

        def defer(*a, **k):
            gate.set()
            assert proceed.wait(25)
            return convert(*a, **k)

        with patch.object(runner, "convert_image", side_effect=defer):
            first = send(c, "first").json["job_id"]
            try:
                assert gate.wait(8)
                ids = [send(c, "queued" + str(i)).json["job_id"] for i in range(m.settings.max_queue_size)]
                assert send(c, "extra").status_code == 409
                for j in ids:
                    assert (
                        c.post("/api/jobs/" + j + "/control", json={"action": "cancel"}).json["job"]["status"]
                        == "cancelled"
                    )
                r = send(c, "retry")
                assert r.status_code == 202 and m._queue.qsize() == 1
                assert m._queue.unfinished_tasks == 2
            finally:
                proceed.set()
        assert finish(m, first)["status"] == "completed"
        assert finish(m, r.json["job_id"])["status"] == "completed"
        for _ in range(200):
            if not m._queue.unfinished_tasks:
                break
            time.sleep(0.01)
        assert m._queue.unfinished_tasks == 0
        r = send(c, "retry")
        assert r.status_code == 202 and finish(m, r.json["job_id"])["status"] == "completed"


def test_deleted_key_never_replays_or_restarts(tmp_path):
    with session(tmp_path) as (c, m, _):
        key = job(c, m, "one")
        assert send(c, "one").json["job_id"] == key
        assert c.delete("/api/history/terminal").json["deleted"] == 1
        gone = send(c, "one")
        assert gone.status_code == 410 and gone.json == {"error": "job_removed"}
        assert send(c, "one", name="other.png").status_code == 409
        assert not m.all_statuses()
        assert job(c, m, "two") != key


@pytest.mark.parametrize("outcome", ["complete", "error", "cancel", "full"])
def test_provider_preserves_shared_import(tmp_path, outcome, monkeypatch):
    import queue

    from batchconv.compute.preparation import LocalSource
    from batchconv.core.models import JobSpec

    with session(tmp_path) as (c, m, s):
        key = "a" * 32
        path = m.settings.import_dir / key / "source.bin"
        path.parent.mkdir()
        path.write_bytes(pic)
        assert m.imports.acquire(key, "other", "photo.png") == path
        src = LocalSource.capture(m.settings, path, "photo.png", len(pic))
        spec = JobSpec("converter", "convert", src.asset, "image_to_bmp")
        local = s.local
        token = local.prepare(spec, src)
        if outcome == "full":
            with patch.object(m._queue, "put_nowait", side_effect=queue.Full), pytest.raises(queue.Full):
                local.submit(token)
        else:
            gate, proceed = Event(), Event()
            convert = runner.convert_image

            def delay(*args, **kwargs):
                gate.set()
                assert proceed.wait(10)
                if outcome == "error":
                    raise ValueError("invalid_file")
                return convert(*args, **kwargs)

            monkeypatch.setattr(runner, "convert_image", delay)
            j = local.submit(token).ref.job_id
            try:
                assert gate.wait(7)
                assert m.imports.entries[key].holders == {"other", j}
                if outcome == "cancel":
                    assert m.control(j, "cancel")[0]
            finally:
                proceed.set()
            assert (
                finish(m, j)["status"]
                == dict(complete="completed", cancel="cancelled", error="failed")[outcome]
            )
        assert m.imports.entries[key].holders == {"other"}
        assert path.read_bytes() == pic
        if outcome == "complete":
            assert m.imports.request_delete(key) == "pending_delete"
        m.imports.release(key, "other")
        assert path.exists() == (outcome != "complete")


def test_stop_timeout_releases_waiting_import(tmp_path, monkeypatch):
    with session(tmp_path) as (c, m, _):
        started, resume = Event(), Event()
        convert = runner.convert_image

        def delay(*args, **kwargs):
            started.set()
            assert resume.wait(10)
            return convert(*args, **kwargs)

        monkeypatch.setattr(runner, "convert_image", delay)
        active = send(c, "active").json["job_id"]
        try:
            assert started.wait(5)
            key = "a" * 32
            path = m.settings.import_dir / key / "source.bin"
            path.parent.mkdir()
            path.write_bytes(pic)
            res = c.post(
                "/api/jobs/import",
                json={
                    "profile_id": "image_to_bmp",
                    "import_id": key,
                    "original_name": "a.png",
                    "retain": False,
                },
            )
            queued = res.json["job_id"]
            assert path.exists()
            m.close(timeout=0)
            assert m._worker.is_alive() and m.status(queued)["status"] == "cancelled"
            assert not path.exists() and not m._leases and queued not in m._runtime_profiles
            assert m.database.get_job(queued)["error_code"] == "app_closed"
        finally:
            resume.set()
        assert finish(m, active)["status"] == "cancelled"
        m.close()
        assert not m._queue.unfinished_tasks


def test_discard_preserves_fifo_and_inflight_count(tmp_path, monkeypatch):
    with session(tmp_path) as (c, m, _):
        started, resume = Event(), Event()
        run = m._run_job
        order = []

        def delay(key):
            started.set()
            assert resume.wait(10)
            order.append(key)
            return run(key)

        monkeypatch.setattr(m, "_run_job", delay)
        first = send(c, "first").json["job_id"]
        try:
            assert started.wait(5)
            ids = [send(c, str(i)).json["job_id"] for i in range(5)]
            for key in [first, ids[1], ids[3]]:
                assert m.control(key, "cancel")[0]
                assert not m.control(key, "cancel")[0]
            assert m._queue.qsize() == 3 and m._queue.unfinished_tasks == 4
        finally:
            resume.set()
        assert finish(m, ids[-1])["status"] == "completed"
        assert order == [first, *ids[::2]]
        assert m.status(first)["status"] == "cancelled"


def test_missing_result_during_archive_selection_is_not_a_server_error(tmp_path, monkeypatch):
    with session(tmp_path) as (client, manager, _):
        key = job(client, manager, "removed-after-lookup")
        original = manager.get_output

        def vanish(job_id):
            item = original(job_id)
            if item:
                item[0].unlink()
            return item

        monkeypatch.setattr(manager, "get_output", vanish)
        response = client.post("/api/archives", json={"job_ids": [key]})
        assert response.status_code == 409
        assert response.json == {"error": "job_result_not_ready"}
        assert not list(manager.settings.archive_dir.iterdir())


@pytest.mark.parametrize("memory", [True, False])
def test_archive_preflight_resource_failure_is_reported(tmp_path, monkeypatch, memory):
    import errno
    import shutil

    with session(tmp_path) as (client, manager, _):
        key = job(client, manager, "resource")
        original = shutil.disk_usage

        def pressure(path):
            if path == manager.settings.archive_dir:
                if memory:
                    raise MemoryError
                raise OSError(errno.ENOSPC, "storage")
            return original(path)

        with monkeypatch.context() as patcher:
            patcher.setattr(shutil, "disk_usage", pressure)
            response = client.post("/api/archives", json={"job_ids": [key]})
        assert response.status_code == (503 if memory else 507)
        assert response.json == {"error": "insufficient_memory" if memory else "insufficient_storage"}
        assert not list(manager.settings.archive_dir.iterdir())
        assert client.post("/api/archives", json={"job_ids": [key]}).status_code == 201


def test_malformed_result_path_in_history_is_not_a_file(tmp_path):
    with session(tmp_path) as (client, manager, _):
        key = job(client, manager, "broken-history")
        row = manager.database.get_job(key)
        result = manager.get_output(key)[0]
        original = result.read_bytes()
        row["output_relpath"] = row["output_relpath"].encode()
        manager.database.upsert_job(row)
    with session(tmp_path) as (client, manager, _):
        assert manager.get_output(key) is None
        assert manager.status(key)["error_code"] == "result_unavailable"
        assert client.delete("/api/history/terminal").json["deleted"] == 1
        assert result.read_bytes() == original


def test_converter_duration_uses_packaged_android_probe(tmp_path, monkeypatch):
    import shutil
    import sys
    import wave
    from types import SimpleNamespace

    probe = shutil.which("ffprobe")
    if not probe:
        pytest.skip("FFprobe is not installed")
    native = tmp_path / "native"
    native.mkdir()
    shutil.copy2(probe, native / "libffprobebin.so")
    source = tmp_path / "sample input.bin"
    with wave.open(str(source), "wb") as stream:
        stream.setparams((1, 2, 8000, 0, "NONE", ""))
        stream.writeframes(bytes(32000))

    with session(tmp_path / "data") as (_, manager, _):
        assert manager._optional_duration(source) == 2.0
        activity = SimpleNamespace(getApplicationInfo=lambda: SimpleNamespace(nativeLibraryDir=str(native)))
        bridge = SimpleNamespace(autoclass=lambda name: SimpleNamespace(mActivity=activity))
        monkeypatch.setitem(sys.modules, "jnius", bridge)
        monkeypatch.setenv("ANDROID_ARGUMENT", "test")
        monkeypatch.setenv("PATH", "")
        assert manager._optional_duration(source) == 2.0
        assert manager._optional_duration(tmp_path / "missing") is None
        (native / "libffprobebin.so").unlink()
        assert manager._optional_duration(source) is None


def test_inaccessible_result_directory_does_not_stop_worker(tmp_path):
    with session(tmp_path) as (client, manager, _):
        directory = manager.settings.result_dir
        directory.rmdir()
        directory.write_bytes(b"keep")
        key = send(client, "before").json["job_id"]
        manager._queue.join()
        assert directory.read_bytes() == b"keep"
        assert manager._worker.is_alive()
        assert manager.status(key)["status"] == "failed"
        assert manager.database.get_job(key)["status"] == "failed"
        assert manager.get_output(key) is None
        directory.unlink()
        directory.mkdir()
        job(client, manager, "after")


@pytest.mark.parametrize("damage", ["blob", "text", "nonfinite", "deep", "oversize_integer"])
def test_corrupt_result_report_is_isolated_on_restart(tmp_path, damage):
    import json

    values = {
        "blob": b"\xff",
        "text": b"\xff",
        "nonfinite": '{"duration":NaN}',
        "deep": '{"input":' + "[" * 1500 + "]" * 1500 + "}",
        "oversize_integer": '{"size":' + "9" * 5000 + "}",
    }
    with session(tmp_path) as (client, manager, _):
        good = job(client, manager, "good")
        key = job(client, manager, "broken")
        output = manager.get_output(key)[0].read_bytes()
        with manager.database.connection() as conn:
            query = "CAST(? AS TEXT)" if damage == "text" else "?"
            conn.execute(
                f"UPDATE jobs SET result_metadata_json={query} WHERE job_id=?",
                (values[damage], key),
            )
    with session(tmp_path) as (client, manager, _):
        assert manager.database.get_job(key)["result_metadata"] == {}
        response = client.get("/api/history")
        assert response.status_code == 200
        items = json.loads(response.data)["items"]
        assert {item["job_id"] for item in items if item["result_available"]} == {key, good}
        assert client.get(f"/api/jobs/{key}/result").data == output
        assert job(client, manager, "new")


@pytest.mark.parametrize("broken", ["{", "[]", b"\xff"])
def test_corrupt_job_metadata_cannot_bypass_result_integrity(tmp_path, broken):
    with session(tmp_path) as (client, manager, _):
        key = job(client, manager, "broken")
        path = manager.get_output(key)[0]
        with manager.database.connection() as conn:
            conn.execute("UPDATE jobs SET job_metadata_json=? WHERE job_id=?", (broken, key))
    replacement = b"x" * path.stat().st_size
    path.write_bytes(replacement)
    with session(tmp_path) as (client, manager, _):
        assert manager.status(key)["error_code"] == "result_unavailable"
        assert client.get(f"/api/jobs/{key}/result").status_code == 409
        assert client.post("/api/archives", json={"job_ids": [key]}).status_code == 409
        assert not client.get("/api/history").json["items"][0]["result_available"]
        assert path.read_bytes() == replacement

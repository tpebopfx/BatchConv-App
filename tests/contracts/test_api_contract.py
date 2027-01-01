"""Public HTTP and storage contract recorded on commit 67e9644."""

import io
import json
import re
from contextlib import closing
from pathlib import Path

import pytest
from flask import url_for
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Response

from batchconv.api import create_app, runtime_report
from batchconv.formats import FormatRegistry
from batchconv.json_input import CONTROL_BYTES
from batchconv.settings import Settings

BASE = json.loads(Path(__file__).with_name("api.json").read_text())
PROTECTED = [
    (path, next(iter(set(methods) - {"HEAD", "OPTIONS"})))
    for path, (_, methods) in BASE["routes"].items()
    if path.startswith("/api/") and path not in {"/api/health", "/api/dev-config"}
]


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    root = tmp_path_factory.mktemp("http")
    app = create_app(Settings(root), registry=FormatRegistry(ffmpeg_path=str(root / "absent")))
    app.testing = True
    try:
        yield app
    finally:
        app.extensions["batchconv_manager"].close()


def auth(app):
    return {"X-App-Token": app.config["APP_TOKEN"]}


def assert_headers(response):
    assert {k: response.headers[k] for k in BASE["headers"]} == BASE["headers"]


def test_exact_endpoint_names_methods_and_notebook_aliases(app):
    rules = list(app.url_map.iter_rules())
    assert len(rules) == len(BASE["routes"])
    assert {r.rule: [r.endpoint, sorted(r.methods)] for r in rules} == BASE["routes"]
    with app.test_request_context():
        assert url_for("download_encoder_notebook") == "/api/encoder/notebook"
    for url in ("/api/handoffs/colab/notebook", "/api/encoder/notebook"):
        with app.test_client().get(url, headers=auth(app)) as response:
            assert response.status_code == 200
            assert response.mimetype == "application/x-ipynb+json"
            assert response.data == Path("colab/BatchConv_Encoder.ipynb").read_bytes()
            assert response.headers["Cache-Control"] == "no-store"
            assert_headers(response)


def test_schema_and_connection_policy(app):
    database = app.extensions["batchconv_database"]
    with database.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        rows = db.execute("SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name")
        assert [list(row) for row in rows] == BASE["schema"]


def test_resources_and_runtime(app, monkeypatch, tmp_path):
    client = app.test_client()
    files = {
        "/": Path("ui/index.html"),
        "/assets/app.js": Path("ui/app.js"),
        "/license-text/Apache-2.0.txt": Path("LICENSES/upstream/Apache-2.0.txt"),
    }
    expected = {uri: p.read_bytes() for uri, p in files.items()}
    monkeypatch.chdir(tmp_path)
    for uri, data in expected.items():
        with client.get(uri) as response:
            assert response.status_code == 200 and response.data == data
            assert_headers(response)
    assert client.get("/api/dev-config").status_code == 404
    assert client.get("/api/health").json["status"] == "ok"
    assert client.get("/api/formats", headers=auth(app)).json["runtime"] == runtime_report(
        app.extensions["batchconv_registry"]
    )


class UnreadBody(io.BytesIO):
    def read(self, *args, **kwargs):
        pytest.fail("body accessed before authorization")

    readinto = readline = readlines = read


@pytest.mark.parametrize("rule,method", PROTECTED)
def test_every_private_endpoint_rejects_before_reading_body(app, rule, method):
    url = re.sub(r"<[^>]+>", "a" * 32, rule)
    for headers, code, reason in [
        ({}, 401, "unauthorized"),
        ({"X-App-Token": "wrong"}, 401, "unauthorized"),
        (dict(auth(app), Origin="https://wrong.example"), 403, "invalid_origin"),
        (dict(auth(app), Host="wrong.example"), 403, "invalid_host"),
    ]:
        with closing(
            EnvironBuilder(path=url, method=method, headers=headers, content_type="application/json")
        ) as builder:
            env = builder.get_environ()
            env["wsgi.input"] = UnreadBody(b"{}")
            env["CONTENT_LENGTH"] = "2"
            with Response.from_app(app, env) as response:
                assert response.status_code == code
                assert response.json == {"error": reason}
                assert response.headers["Cache-Control"] == "no-store"
                assert_headers(response)


@pytest.mark.parametrize(
    "url",
    [
        "/api/encoder/analyze/import",
        "/api/encoder/jobs",
        "/api/jobs/import",
        "/api/encoder/colab-manifest",
        "/api/archives",
        "/api/jobs/abc/control",
    ],
)
def test_control_endpoints_reject_unknown_fields_and_oversize_before_dispatch(app, url):
    client = app.test_client()
    response = client.post(url, headers=auth(app), json={"unexpected": True})
    assert response.status_code == 400 and response.json == {"error": "invalid_request"}
    response = client.post(
        url, headers=auth(app), data=b" " * (CONTROL_BYTES + 1), content_type="application/json"
    )
    assert response.status_code == 413 and response.json["error"] == "file_too_large"
    assert_headers(response)


def test_declared_length_uses_batch_limit_only_for_handoff(app):
    settings = app.extensions["batchconv_manager"].settings
    for url, limit in [
        ("/api/jobs", settings.max_file_bytes),
        ("/api/encoder/analyze", settings.max_file_bytes),
        ("/api/handoffs/colab", settings.max_pending_bytes),
    ]:
        with closing(
            EnvironBuilder(
                path=url, method="POST", headers=auth(app), content_type="multipart/form-data; boundary=x"
            )
        ) as builder:
            env = builder.get_environ()
            env["wsgi.input"] = UnreadBody()
            env["CONTENT_LENGTH"] = str(limit + 2 * 1024**2 + 1)
            response = Response.from_app(app, env)
            assert response.status_code == 413 and response.json["error"] == "file_too_large"
            assert_headers(response)


def test_concurrent_retry_precedes_import_lease_and_is_scoped_to_one_app(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from PIL import Image

    registry = FormatRegistry(ffmpeg_path=str(tmp_path / "missing"))
    settings = Settings(tmp_path / "first")
    app = create_app(settings, registry=registry)
    manager = app.extensions["batchconv_manager"]
    key = "c" * 32
    source = settings.import_dir / key / "source.bin"
    source.parent.mkdir()
    Image.new("RGB", (11, 17), "orange").save(source, "PNG")
    headers = {**auth(app), "Idempotency-Key": "same-attempt"}
    payload = {"import_id": key, "original_name": "input.png", "profile_id": "image_to_png"}
    uri = "/api/jobs/import"
    gate = Barrier(4)

    def send():
        gate.wait(timeout=10)
        return app.test_client().post(uri, headers=headers, json=payload)

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = [task.result(timeout=20) for task in [pool.submit(send) for _ in range(4)]]
        assert all(r.status_code == 202 and r.json == replies[0].json for r in replies)
        assert len(manager.database.list_jobs()) == 1
        client = app.test_client()
        conflict = client.post("/api/encoder/jobs", headers=headers, json={"input_id": key})
        assert conflict.status_code == 409 and conflict.json == {"error": "request_conflict"}
        assert client.post(uri, headers=headers, json=payload).json == replies[0].json

        other = create_app(Settings(tmp_path / "second"), registry=registry)
        try:
            own_headers = {**headers, **auth(other)}
            missing = other.test_client().post(uri, headers=own_headers, json=payload)
            assert missing.status_code == 404 and missing.json == {"error": "import_not_found"}
        finally:
            other.extensions["batchconv_manager"].close()
    finally:
        manager.close()


def test_deferred_import_cleanup_failure_does_not_lose_submission(tmp_path, monkeypatch):
    """A fast worker can finish before the HTTP request releases its own lease."""
    import shutil
    from threading import Event

    from PIL import Image

    settings = Settings(tmp_path / "data")
    app = create_app(settings, registry=FormatRegistry(ffmpeg_path=str(tmp_path / "missing")))
    manager = app.extensions["batchconv_manager"]
    key = "d" * 32
    path = settings.import_dir / key / "source.bin"
    path.parent.mkdir()
    Image.new("RGB", (9, 7), "red").save(path, "PNG")
    headers = {**auth(app), "Idempotency-Key": "fast-import"}
    data = {"import_id": key, "original_name": "file.png", "profile_id": "image_to_png"}
    client = app.test_client()
    completed = Event()
    release = manager.imports.release
    remove = shutil.rmtree
    failures = []

    def worker_first(import_id, holder):
        if holder.startswith("request:"):
            assert completed.wait(5)
            release(import_id, holder)
        else:
            release(import_id, holder)
            completed.set()

    def fail_once(directory, *args, **kwargs):
        if directory == path.parent and not failures:
            failures.append(True)
            raise PermissionError("temporary failure")
        return remove(directory, *args, **kwargs)

    try:
        monkeypatch.setattr(manager.imports, "release", worker_first)
        monkeypatch.setattr(shutil, "rmtree", fail_once)
        first = client.post("/api/jobs/import", headers=headers, json=data)
        second = client.post("/api/jobs/import", headers=headers, json=data)
        assert failures and completed.is_set()
        assert (first.status_code, second.status_code) == (202, 202)
        assert first.json == second.json
        assert len(manager.database.list_jobs()) == 1
        assert manager.status(first.json["job_id"])["status"] == "completed"
        assert path.is_file() and manager.imports.entries[key].pending
        assert not manager.imports.entries[key].holders
        assert client.delete(f"/api/imports/{key}", headers=auth(app)).json == {"status": "deleted"}
        assert not path.parent.exists() and key not in manager.imports.entries
    finally:
        manager.close()

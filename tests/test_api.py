import hashlib
import io
import json
import shutil
import subprocess
import time

import pytest
from PIL import Image

pytest.importorskip("flask")

from batchconv.api import create_app  # noqa: E402
from batchconv.database import HistoryDatabase  # noqa: E402
from batchconv.formats import FormatRegistry  # noqa: E402
from batchconv.jobs import JobManager  # noqa: E402
from batchconv.settings import Settings  # noqa: E402


def make_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", (9, 7), (20, 40, 60, 100)).save(buffer, "PNG")
    return buffer.getvalue()


def test_api_auth_upload_convert_status_and_download(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        max_file_bytes=1024 * 1024,
        min_free_bytes=1024,
        allow_dev_token_endpoint=True,
    )
    settings.prepare()
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    app = create_app(settings, registry=registry, database=database, manager=manager, api_token="test-token")
    client = app.test_client()
    try:
        assert client.get("/api/formats", headers={"Host": "127.0.0.1:5000"}).status_code == 401
        headers = {"X-App-Token": "test-token", "Host": "127.0.0.1:5000"}
        response = client.post(
            "/api/jobs",
            headers=headers,
            data={
                "profile_id": "image_to_jpeg",
                "file": (io.BytesIO(make_png()), "../../photo.png"),
            },
            content_type="multipart/form-data",
        )
        assert response.status_code == 202, response.get_json()
        job_id = response.get_json()["job_id"]
        deadline = time.monotonic() + 10
        status = None
        while time.monotonic() < deadline:
            status = client.get(f"/api/jobs/{job_id}", headers=headers).get_json()
            if status["status"] in {"completed", "failed", "cancelled"}:
                break
            time.sleep(0.05)
        assert status["status"] == "completed", status
        result = client.get(f"/api/jobs/{job_id}/result", headers=headers)
        assert result.status_code == 200
        assert result.data.startswith(b"\xff\xd8\xff")
        assert result.headers["Content-Type"].startswith("image/jpeg")
        assert "photo.jpg" in result.headers["Content-Disposition"]
        assert len(database.list_jobs()) == 1
    finally:
        manager.close()


def test_api_enqueues_and_discards_native_private_import(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        max_file_bytes=1024 * 1024,
        min_free_bytes=1024,
        allow_dev_token_endpoint=True,
    )
    settings.prepare()
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    app = create_app(settings, registry=registry, database=database, manager=manager, api_token="test-token")
    client = app.test_client()
    headers = {"X-App-Token": "test-token", "Host": "127.0.0.1:5000"}
    import_id = "b" * 32
    import_dir = settings.import_dir / import_id
    import_dir.mkdir(parents=True)
    (import_dir / "source.bin").write_bytes(make_png())
    try:
        response = client.post(
            "/api/jobs/import",
            headers=headers,
            json={
                "import_id": import_id,
                "original_name": "saf-photo.png",
                "profile_id": "image_to_jpeg",
            },
        )
        assert response.status_code == 202, response.get_json()
        job_id = response.get_json()["job_id"]
        deadline = time.monotonic() + 10
        status = None
        while time.monotonic() < deadline:
            status = client.get(f"/api/jobs/{job_id}", headers=headers).get_json()
            if status["status"] in {"completed", "failed", "cancelled"}:
                break
            time.sleep(0.05)
        assert status["status"] == "completed", status
        assert not import_dir.exists()

        removable_id = "c" * 32
        removable = settings.import_dir / removable_id
        removable.mkdir(parents=True)
        (removable / "source.bin").write_bytes(b"temporary")
        deleted = client.delete(f"/api/imports/{removable_id}", headers=headers)
        assert deleted.status_code == 200
        assert not removable.exists()
    finally:
        manager.close()


def test_api_rejects_wrong_origin_and_invalid_profile(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", allow_dev_token_endpoint=True)
    settings.prepare()
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    app = create_app(settings, registry=registry, database=database, manager=manager, api_token="test-token")
    app.config["LOCAL_ORIGIN"] = "http://127.0.0.1:5000"
    client = app.test_client()
    try:
        headers = {"X-App-Token": "test-token", "Host": "127.0.0.1:5000", "Origin": "https://evil.example"}
        assert client.get("/api/formats", headers=headers).status_code == 403
        headers.pop("Origin")
        invalid = client.post(
            "/api/jobs",
            headers=headers,
            data={
                "profile_id": "shell_command",
                "file": (io.BytesIO(make_png()), "photo.png"),
            },
            content_type="multipart/form-data",
        )
        assert invalid.status_code == 400
    finally:
        manager.close()


def test_api_credentials_and_results_are_not_cacheable(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", allow_dev_token_endpoint=True)
    settings.prepare()
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    app = create_app(settings, registry=registry, database=database, manager=manager, api_token="test-token")
    client = app.test_client()
    try:
        dev_config = client.get("/api/dev-config", headers={"Host": "127.0.0.1:5000"})
        assert dev_config.status_code == 200
        assert dev_config.headers["Cache-Control"] == "no-store"
        health = client.get("/api/health", headers={"Host": "127.0.0.1:5000"})
        assert health.headers["Cache-Control"] == "no-store"
    finally:
        manager.close()


def test_colab_notebook_endpoint_requires_token_and_serves_self_contained_notebook(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", allow_dev_token_endpoint=True)
    settings.prepare()
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    app = create_app(settings, registry=registry, database=database, manager=manager, api_token="test-token")
    client = app.test_client()
    try:
        assert client.get("/api/encoder/notebook", headers={"Host": "127.0.0.1:5000"}).status_code == 401
        response = client.get(
            "/api/encoder/notebook", headers={"Host": "127.0.0.1:5000", "X-App-Token": "test-token"}
        )
        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("application/x-ipynb+json")
        notebook = __import__("json").loads(response.data)
        assert notebook["nbformat"] == 4
        assert "batchconv_encoder_worker.py" in "".join(notebook["cells"][2]["source"])
    finally:
        manager.close()


def test_colab_manifest_binds_the_exact_imported_video_with_sha256(tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg is not installed")
    settings = Settings(
        data_dir=tmp_path / "data",
        max_file_bytes=8 * 1024 * 1024,
        min_free_bytes=1024,
        allow_dev_token_endpoint=True,
    )
    settings.prepare()
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    app = create_app(settings, registry=registry, database=database, manager=manager, api_token="test-token")
    client = app.test_client()
    headers = {"X-App-Token": "test-token", "Host": "127.0.0.1:5000"}
    import_id = "d" * 32
    import_dir = settings.import_dir / import_id
    import_dir.mkdir(parents=True)
    source = import_dir / "source.bin"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=160x90:rate=12",
            "-t",
            "1",
            "-c:v",
            "mpeg4",
            "-q:v",
            "5",
            "-an",
            "-f",
            "mp4",
            str(source),
        ],
        check=True,
        timeout=30,
    )
    try:
        response = client.post(
            "/api/encoder/colab-manifest",
            headers=headers,
            json={
                "input_id": import_id,
                "original_name": "sample.mp4",
                "job_type": "encoder_compress_quality",
                "options": {"resolution": "source", "quality_preset": "high"},
            },
        )
        assert response.status_code == 200, response.get_json()
        manifest = response.get_json()["manifest"]
        assert manifest["source"]["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
        assert manifest["source"]["size_bytes"] == source.stat().st_size
        assert manifest["provider"] == "colab_notebook_manual_handoff"
        assert "source.bin" not in json.dumps(manifest)
    finally:
        manager.close()


def test_job_documents_limit_utf8_bytes_and_nesting():
    from batchconv.json_input import read_object

    text = '{"name":"видео 🦊.mp4"}'
    size = len(text.encode("utf-8"))
    assert read_object(text, size) == read_object(text.encode(), size) == {"name": "видео 🦊.mp4"}
    for content in (text, text.encode()):
        with pytest.raises(ValueError, match="document_too_large"):
            read_object(content, size - 1)
    for bad in (
        '{"a":1,"\\u0061":2}',
        '{"a":{"x":0,"x":1}}',
        '{"a":' + "[" * 13 + "]" * 13 + "}",
        '{"a":' + "[" * 2000 + "]" * 2000 + "}",
        '{"\\ud800":0}',
        '{"n":1e9999}',
        '{"n":NaN}',
        "[]",
        "null",
    ):
        with pytest.raises(ValueError):
            read_object(bad, 8192)

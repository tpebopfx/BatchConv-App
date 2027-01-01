import io
import json
import subprocess
import time
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from batchconv.api import create_app
from batchconv.database import HistoryDatabase
from batchconv.encoder import (
    EncoderError,
    _normalize_stream,
    analyze_video,
    build_colab_manifest,
    build_comparison,
    build_encoder_profile,
    calculate_target_bitrate,
)
from batchconv.formats import FormatRegistry, detect_ffmpeg_capabilities
from batchconv.handoff import describe_source
from batchconv.jobs import safe_display_name
from batchconv.settings import Settings
from batchconv.verification import verify_geometry
from colab.encoder_worker import WorkerError, run_batch, run_encoder
from scripts.check_android_apk import check_flags
from scripts.check_audit import clean


@pytest.fixture(scope="module")
def registry():
    return FormatRegistry()


@pytest.fixture
def client(tmp_path, registry):
    app = create_app(Settings(data_dir=tmp_path, min_free_bytes=1024), registry=registry, api_token="abc")
    app.config.update(LOCAL_HOST="localhost", LOCAL_ORIGIN="http://localhost")
    with app.test_client() as c:
        c.environ_base["HTTP_X_APP_TOKEN"] = "abc"
        yield c
    app.extensions["batchconv_manager"].close()


def ff(path, *args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args, str(path)], check=True, timeout=90)
    return path


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    return ff(
        tmp_path_factory.mktemp("media") / "clip.mp4",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=320x180:r=30000/1001:d=2",
        "-f",
        "lavfi",
        "-i",
        "sine=d=2",
        "-metadata",
        "title=TEST_METADATA",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
    )


def select(client, video):
    with video.open("rb") as source:
        response = client.post("/api/encoder/analyze", data={"file": (source, video.name)})
    assert response.status_code == 200, response.json
    return {
        **{k: response.json[k] for k in ["input_id", "original_name"]},
        "job_type": "encoder_compatibility",
        "options": {},
    }


def finish(client, job):
    until = time.monotonic() + 90
    while time.monotonic() < until:
        result = client.get("/api/jobs/" + job).json
        if result["status"] in {"completed", "failed", "cancelled"}:
            return result
        time.sleep(0.05)
    raise TimeoutError


def prepare_both_handoffs(client, video, payload):
    v1 = client.post("/api/encoder/colab-manifest", json=payload)
    item = {k: payload[k] for k in ("job_type", "options") if k in payload}
    with video.open("rb") as source:
        v2 = client.post(
            "/api/handoffs/colab",
            data={"request": json.dumps({"items": [item], "locale": "en"}), "0": (source, video.name)},
        )
    return v1, v2


def test_options_errors_do_not_enqueue_or_consume_import(client, video, tmp_path, monkeypatch):
    body = select(client, video)
    db = client.application.extensions["batchconv_database"]
    manager = client.application.extensions["batchconv_manager"]
    key = body["input_id"]
    url = "/api/encoder/jobs"
    headers = {"Idempotency-Key": "correct-and-retry"}
    with monkeypatch.context() as guard:
        guard.setattr(manager, "enqueue", lambda *a, **kw: pytest.fail("invalid job reached queue"))
        for options in (None, False, 0, 0.0, "", [], [1], True, {"other": 1}, {"fps": True}):
            invalid = {**body, "options": options}
            v1, v2 = prepare_both_handoffs(client, video, invalid)
            response = client.post(url, json=invalid, headers=headers)
            assert response.status_code == v1.status_code == v2.status_code == 400, options
            expected = "invalid_fps" if options == {"fps": True} else "invalid_encoder_options"
            assert response.json["error"] == expected
            assert not manager.imports.entries[key].holders
            assert not db.list_jobs()
            assert not list((tmp_path / "work").iterdir())
            assert not list((tmp_path / "results").iterdir())
    assert manager.imports.path(key).read_bytes() == video.read_bytes()
    accepted = client.post(url, json=body, headers=headers)
    assert accepted.status_code == 202
    assert client.post(url, json=body, headers=headers).json == accepted.json
    assert finish(client, accepted.json["job_id"])["status"] == "completed"
    assert len(db.list_jobs()) == 1


def test_omitted_options_and_empty_object_use_same_defaults(client, video):
    body = select(client, video)
    del body["options"]
    plans = []
    for extra in ({}, {"options": {}}):
        payload = {**body, **extra}
        v1, v2 = prepare_both_handoffs(client, video, payload)
        assert v1.status_code == v2.status_code == 200
        accepted = client.post("/api/encoder/jobs", json=payload)
        assert accepted.status_code == 202
        plans.append(accepted.json["plan"]["options"])
        assert finish(client, accepted.json["job_id"])["status"] == "completed"
    assert plans[0] == plans[1]


def test_retry_identity_retention_archive(client, video, tmp_path):
    request = select(client, video)
    url = "/api/encoder/jobs"
    first = client.post(url, json={**request, "client_request_id": "abc"})
    assert first.status_code == 202, first.json
    assert client.post(url, json={**request, "client_request_id": "abc"}).json == first.json
    conflict = client.post(
        url, json={**request, "options": {"resolution": "720p"}, "client_request_id": "abc"}
    )
    assert conflict.status_code == 409 and conflict.json["error"] == "request_conflict"
    job1 = first.json["job_id"]
    assert finish(client, job1)["status"] == "completed"
    second = client.post(
        url,
        json={
            **request,
            "client_request_id": "def",
            "job_type": "encoder_compress_target",
            "options": {"target_size_bytes": 1000000, "preserve_metadata": False},
        },
    )
    job2 = second.json["job_id"]
    assert job2 != job1
    deleted = client.delete("/api/imports/" + request["input_id"])
    assert deleted.json["status"] == "pending_delete"
    status = finish(client, job2)
    assert status["status"] == "completed", status
    assert status["result_metadata"]["target_deviation_percent"] is not None
    assert client.post(url, json=request).status_code >= 400
    assert not list((tmp_path / "work").iterdir())
    archive = client.post("/api/archives", json={"job_ids": [job1, job2]}).json
    response = client.get("/api/archives/" + archive["archive_id"] + "/result")
    with zipfile.ZipFile(io.BytesIO(response.data)) as z:
        assert set(z.namelist()) == {"clip.mp4", "clip_1.mp4"}
        assert z.testzip() is None
        assert b"TEST_METADATA" not in z.read("clip_1.mp4")


def test_cancel_and_retry(client, video):
    request = select(client, video)
    job = client.post("/api/encoder/jobs", json=request).json["job_id"]
    control = client.post(f"/api/jobs/{job}/control", json={"action": "cancel"})
    assert control.status_code == 200
    assert finish(client, job)["status"] == "cancelled"
    assert client.get(f"/api/jobs/{job}/result").status_code == 409
    retry = client.post("/api/encoder/jobs", json=request)
    assert finish(client, retry.json["job_id"])["status"] == "completed"


def test_android_boundaries(client):
    assert client.get("/api/dev-config").status_code == 404
    assert client.get("/api/formats", headers={"X-App-Token": "wrong"}).status_code == 401
    assert client.get("/api/formats", headers={"Origin": "https://example.org"}).status_code == 403
    assert client.get("/api/formats", headers={"Host": "localhost:5555"}).status_code == 403
    assert client.delete("/api/imports/bad").status_code == 400
    assert client.get("/api/health").json["status"] == "ok"


def test_upload_mismatch_animated_and_unicode(client):
    buf = io.BytesIO()
    Image.new("RGB", (9, 7)).save(buf, "PNG")

    def submit(name):
        return client.post(
            "/api/jobs", data={"file": (io.BytesIO(buf.getvalue()), name), "profile_id": "image_to_png"}
        )

    assert submit("а.jpg").status_code == 415
    assert safe_display_name("я🦊" * 200 + ".part.JPEG").endswith(".JPEG")
    buf = io.BytesIO()
    Image.new("RGB", (9, 7)).save(buf, "PNG", save_all=True, append_images=[Image.new("RGB", (9, 7), "red")])
    assert submit("multi.png").json["error"] == "animated_image_unsupported"


@pytest.mark.parametrize(
    "width,height,angle,sar,expected",
    [
        (3840, 2160, -90, "1:1", (1080, 1920)),
        (720, 1280, 0, "1:1", (720, 1280)),
        (2160, 2160, 0, "1:1", (1080, 1080)),
        (3840, 1600, 0, "1:1", (1920, 800)),
        (720, 576, 0, "16:15", (720, 540)),
    ],
)
def test_geometry(registry, width, height, angle, sar, expected):
    v = _normalize_stream(
        dict(width=width, height=height, side_data_list=[dict(rotation=angle)], sample_aspect_ratio=sar)
    )
    _, plan = build_encoder_profile(registry, {"video": v}, "encoder_compatibility", {})
    options = plan["options"]
    assert (options["output_width"], options["output_height"]) == expected
    with pytest.raises(ValueError, match="output_verification_failed"):
        verify_geometry({"width": 320, "height": 180}, options)


def test_real_rotation(tmp_path, video):
    src = ff(tmp_path / "portrait.mp4", "-display_rotation:v:0", "-90", "-i", str(video), "-c", "copy")
    assert analyze_video(src, src.name)["video"]["rotation"] == 270
    manifest = build_colab_manifest(
        src.name,
        src.stat().st_size,
        "encoder_compatibility",
        {},
        describe_source(src.name, io.BytesIO(src.read_bytes()))["sha256"],
    )
    report = run_encoder(manifest, src, tmp_path)
    assert (report["output"]["width"], report["output"]["height"]) == (180, 320)
    assert analyze_video(Path(report["output_path"]), "out.mp4")["video"]["rotation"] == 0


def test_ffv1_integer_audio_and_float_guard(tmp_path, video, registry):
    with pytest.raises(EncoderError, match="lossless_profile_unavailable"):
        build_encoder_profile(registry, analyze_video(video, video.name), "encoder_lossless", {})
    src = ff(tmp_path / "source.mkv", "-i", str(video), "-c:v", "copy", "-c:a", "pcm_s16le")
    digest = describe_source(src.name, io.BytesIO(src.read_bytes()))["sha256"]
    report = run_encoder(
        build_colab_manifest(src.name, src.stat().st_size, "encoder_lossless", {}, digest), src, tmp_path
    )
    assert report["lossless"] is True and report["output"]["codec"] == "ffv1"
    assert report["validation"] == {
        "decoded_video_equal": True,
        "decoded_audio_equal": True,
        "timing_verified": True,
    }


def test_size_directions():
    assert calculate_target_bitrate(25_000_000, 120, 160_000).video_bps == 1481666
    for n in (False, "123", None, -1):
        with pytest.raises(EncoderError):
            calculate_target_bitrate(n, 120, 0)
    for a, b, want in [
        (100000000, 149520000, 49.52),
        (0, 5, None),
        (1, 1, 0),
        (100000000, 99999999, -0.000001),
    ]:
        assert build_comparison(dict(size_bytes=a), dict(size_bytes=b), {})["size_change_percent"] == want


def test_codec_names(monkeypatch):
    monkeypatch.setattr(
        "batchconv.formats._ffmpeg_text",
        lambda _, opt: {
            "-version": "ffmpeg version test",
            "-encoders": " V..... libvpx-vp9 test\n V..... libvpx test",
            "-decoders": " A..... mp3 decoder",
        }.get(opt, ""),
    )
    assert detect_ffmpeg_capabilities(__file__)[1] == {"libvpx", "libvpx-vp9"}


def test_schema_v2_partial_and_duplicates(tmp_path, video, client):
    img = tmp_path / "α.png"
    Image.new("RGB", (25, 17), "red").save(img)
    wav = ff(tmp_path / "sound.wav", "-f", "lavfi", "-i", "sine=d=0.5")
    inputs = [img, wav, video]
    profiles = ["image_to_jpeg", "audio_to_mp3", "video_mp4_h264_aac"]
    body = {"request": json.dumps({"items": [{"profile_id": p} for p in profiles], "locale": "ru"})}
    for k, f in enumerate(inputs):
        body[str(k)] = (io.BytesIO(f.read_bytes()), f.name)
    response = client.post("/api/handoffs/colab", data=body)
    assert response.status_code == 200, response.json
    manifest = response.json["manifest"]
    for payload in (
        (Path("colab") / "BatchConv_Encoder.ipynb").read_bytes(),
        json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
    ):
        assert 0 < len(payload) <= 256 * 1024, "Android MAX_TEXT_EXPORT_BYTES"
    img.write_bytes(b"x" * img.stat().st_size)
    result = run_batch(manifest, inputs, tmp_path)
    assert [r["status"] for r in result["items"]] == ["failed", "completed", "completed"]
    with zipfile.ZipFile(result["zip"]) as archive:
        assert len(archive.namelist()) == 2
    manifest["items"][1]["item_id"] = manifest["items"][0]["item_id"]
    with pytest.raises(WorkerError):
        run_batch(manifest, inputs, tmp_path)


def test_reject_nonfree_and_incomplete_audit():
    with pytest.raises(ValueError):
        check_flags(
            b"--enable-nonfree --enable-libx264 --enable-libopus --enable-libmp3lame --disable-network"
        )
    assert not clean({}, "sample==1")
    assert not clean({"dependencies": [dict(name="sample", version="1", vulns=["NEW"])]}, "sample==1")
    assert clean({"dependencies": [dict(name="sample", version="1", vulns=[])]}, "sample==1")


def test_sql_paging_and_unicode(tmp_path):
    db = HistoryDatabase(tmp_path / "qa.db")
    for i in range(103):
        db.upsert_job(
            dict(
                job_id=f"{i:032x}",
                original_name="Лето '🦊.mp4",
                profile_id="test",
                status="completed",
                created_at="same",
                updated_at="same",
                elapsed_seconds=2,
                output_bytes=1,
                stage="done",
                job_metadata={"v": "🎞"},
            )
        )
    rows = db.list_jobs()
    for _ in range(2):
        rows += db.list_jobs(before=(rows[-1]["created_at"], rows[-1]["job_id"]))
    assert len({r["job_id"] for r in rows}) == len(rows) == 103
    assert rows[-1]["original_name"] == "Лето '🦊.mp4" and rows[-1]["job_metadata"] == {"v": "🎞"}


def test_runtime_and_no_ffmpeg(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    empty = FormatRegistry()
    assert not empty.ffmpeg_path
    assert {p.family for p in empty.all()} == {"image"}
    app = create_app(Settings.for_desktop(tmp_path), registry=empty, api_token="qa")
    try:
        with app.test_client() as test:
            payload = test.get("/api/formats", headers={"X-App-Token": "qa"}).json
            assert not payload["runtime"]["FFmpeg"] and not payload["runtime"]["FFprobe"]
            assert "video_mp4_h264_aac" in payload["portable"]
            assert set(payload["runtime"]["profiles"]) == {p.profile_id for p in empty.all()}
            assert str(tmp_path) not in str(payload)
    finally:
        app.extensions["batchconv_manager"].close()


def test_remux_multiple_tracks(tmp_path, video):
    subtitles = tmp_path / "captions.srt"
    subtitles.write_text("1\n00:00:00,150 --> 00:00:01,500\nПример\n\n")
    src = ff(
        tmp_path / "multi.mkv",
        "-i",
        str(video),
        "-i",
        str(subtitles),
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-map",
        "0:a",
        "-map",
        "1:s",
        "-c",
        "copy",
    )
    with src.open("rb") as stream:
        digest = describe_source(src.name, stream)["sha256"]
    report = run_encoder(
        build_colab_manifest(src.name, src.stat().st_size, "encoder_remux", {}, digest), src, tmp_path
    )
    result = analyze_video(Path(report["output_path"]), "output.mkv")
    assert len(result["audio"]) == 2 and result["subtitles"] == ["subrip"]
    assert result["video"]["codec"] == "h264" and not report["lossless"]


@pytest.mark.parametrize(
    "size,angle,expected",
    [("3840x2160", 0, (1920, 1080)), ("3840x2160", -90, (1080, 1920)), ("1280x720", 0, (1280, 720))],
)
def test_real_silent_hd(tmp_path, size, angle, expected):
    original = ff(
        tmp_path / "source.mp4",
        "-f",
        "lavfi",
        "-i",
        f"color=blue:s={size}:r=24:d=0.25",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-threads",
        "2",
    )
    src = ff(tmp_path / "clip.mp4", "-display_rotation:v:0", str(angle), "-i", str(original), "-c", "copy")
    with src.open("rb") as stream:
        digest = describe_source(src.name, stream)["sha256"]
    report = run_encoder(
        build_colab_manifest(src.name, src.stat().st_size, "encoder_compatibility", {}, digest), src, tmp_path
    )
    analysis = analyze_video(Path(report["output_path"]), "output.mp4")
    v = analysis["video"]
    assert (v["width"], v["height"]) == expected
    assert v["rotation"] == 0 and v["fps"] == 24 and not analysis["audio"]


def test_notebook_replay(tmp_path):
    # Launch the exact delivered cells in a clean interpreter outside the repository.
    import sys

    from batchconv.handoff import batch, converter_item

    src = tmp_path / "открытка.png"
    Image.new("RGB", (101, 75), "blue").save(src)
    with src.open("rb") as stream:
        item = converter_item(describe_source(src.name, stream), "image_to_jpeg")
    (tmp_path / "job.json").write_text(json.dumps(batch([item], "ru")))
    notebook = json.loads(Path("colab/BatchConv_Encoder.ipynb").read_text())
    cells = ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]
    stub = """
import sys, types, shutil, zipfile
from pathlib import Path
cwd=Path.cwd()
queue=iter([cwd/"job.json",cwd/"открытка.png"]*2)
def upload_file():
    shutil.copy(next(queue),Path.cwd())
def download_file(name):
    with zipfile.ZipFile(name) as z:
        assert z.testzip() is None
        assert len(z.namelist())==1 and z.namelist()[0].endswith(".jpg")
    shutil.copy(name,cwd / (Path(name).parent.name+".zip"))
mod=types.ModuleType("google.colab")
mod.files=types.SimpleNamespace(upload=upload_file,download=download_file)
sys.modules["google"]=types.ModuleType("google")
sys.modules["google.colab"]=mod
"""
    replay = tmp_path / "cells.py"
    replay.write_text("\n".join([stub, *cells, cells[-1], "shutil.rmtree(root)"]))
    subprocess.run([sys.executable, "-I", replay], cwd=tmp_path, timeout=90, check=True)
    assert len(list(tmp_path.glob("*.zip"))) == 2


@pytest.mark.parametrize("action", ["resume", "cancel"])
def test_control_first_pass(action, client, video, monkeypatch):
    import os
    import signal

    from batchconv.jobs import runner

    # Stop the real process before exposing it to guarantee a deterministic test window.
    real = runner.run_ffmpeg

    def start(*args, **kwargs):
        args = list(args)
        if kwargs.get("progress_offset") == 0:
            register = args[8]

            def stopped(process):
                os.kill(process.pid, signal.SIGSTOP)
                register(process)

            args[8] = stopped
        return real(*args, **kwargs)

    monkeypatch.setattr(runner, "run_ffmpeg", start)
    request = select(client, video)
    request.update(job_type="encoder_compress_target", options={"target_size_bytes": 1000000})
    jid = client.post("/api/encoder/jobs", json=request).json["job_id"]
    endpoint = f"/api/jobs/{jid}"
    limit = time.monotonic() + 20
    while time.monotonic() < limit:
        status = client.get(endpoint).json
        if status["can_pause"]:
            break
        time.sleep(0.01)
    assert status["can_pause"] and status["stage"] == "encoding_pass1"
    assert client.post(endpoint + "/control", json={"action": "pause"}).status_code == 200
    paused = client.get(endpoint).json
    assert paused["can_resume"] and paused["status"] == "paused"
    assert client.post(endpoint + "/control", json={"action": action}).status_code == 200
    assert finish(client, jid)["status"] == ("cancelled" if action == "cancel" else "completed")


@pytest.mark.parametrize("when", ["between_passes", "verify"])
def test_cancel_boundary(when, client, video, monkeypatch, tmp_path):
    import threading

    from batchconv.jobs import runner

    name = "run_ffmpeg" if when == "between_passes" else "verify_media_output"
    actual = getattr(runner, name)
    started = threading.Event()
    release = threading.Event()

    def end_of_stage(*args, **kwargs):
        result = actual(*args, **kwargs)
        started.set()
        assert release.wait(20)
        return result

    monkeypatch.setattr(runner, name, end_of_stage)
    request = select(client, video)
    request.update(job_type="encoder_compress_target", options={"target_size_bytes": 1000000})
    jid = client.post("/api/encoder/jobs", json=request).json["job_id"]
    try:
        assert started.wait(30)
        url = f"/api/jobs/{jid}"
        if when == "verify":
            assert client.get(url).json["stage"] == "verifying"
        assert client.post(url + "/control", json={"action": "cancel"}).status_code == 200
    finally:
        release.set()
    assert finish(client, jid)["status"] == "cancelled"
    assert not list((tmp_path / "work").iterdir())
    assert not list((tmp_path / "results").iterdir())


def test_apk_guard_multiple_and_stale(tmp_path):
    import os

    check = Path("scripts/verify_android.sh").resolve()
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/old.apk").touch()
    future = time.time() + 10
    (tmp_path / "build-start").touch()
    os.utime(tmp_path / "build-start", (future, future))
    for two in [False, True]:
        if two:
            (tmp_path / "bin/new.apk").touch()
        result = subprocess.run(
            ["bash", str(check), "debug"],
            cwd=tmp_path,
            env={**os.environ, "RUNNER_TEMP": str(tmp_path)},
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        if two:
            assert "Expected one fresh APK" in result.stderr


def test_colab_mixed_batch_and_no_local_engine(client, video, tmp_path, monkeypatch):
    from colab.encoder_worker import check_schema

    picture = tmp_path / "cover.png"
    Image.new("RGB", (96, 64), "navy").save(picture)
    with monkeypatch.context() as patch:
        patch.setenv("PATH", str(tmp_path))
        request = select(client, video)
        req = {
            "items": [
                {"profile_id": "image_to_jpeg"},
                {
                    "import_id": request["input_id"],
                    "name": request["original_name"],
                    "job_type": "encoder_compress_quality",
                    "options": {"preserve_metadata": False},
                },
            ],
            "locale": "en",
        }
        result = client.post(
            "/api/handoffs/colab",
            data={"request": json.dumps(req), "0": (io.BytesIO(picture.read_bytes()), picture.name)},
        )
    assert result.status_code == 200, result.json
    manifest = result.json["manifest"]
    check_schema(manifest, 2)
    result = run_batch(manifest, [video, picture], tmp_path)
    assert [x["status"] for x in result["items"]] == ["completed"] * 2
    with zipfile.ZipFile(result["zip"]) as archive:
        assert {Path(n).suffix for n in archive.namelist()} == {".jpg", ".mp4"}
        assert archive.testzip() is None
    manifest["items"][1]["options"]["command"] = "bad"
    with pytest.raises(WorkerError):
        check_schema(manifest, 2)


@pytest.mark.parametrize(
    "cause,expected",
    [
        ("signature", "Unexpected signing key"),
        ("package", "applicationId"),
        ("abi", "ABI"),
        ("v2", "Missing verified v2 signature"),
        ("v3", "Missing verified v3 signature"),
        ("multiple", "Unexpected signing key"),
        ("malformed", "Invalid release certificate fingerprint"),
        ("missing", "Set the last published versionCode"),
        ("rollback", "Invalid minSdk or versionCode"),
        ("debuggable", "Debuggable release"),
    ],
)
def test_reject_invalid_apk_report(tmp_path, monkeypatch, cause, expected):
    import sys

    import scripts.check_android_apk as verifier

    apk = tmp_path / "test.apk"
    with zipfile.ZipFile(apk, "w") as z:
        z.writestr("lib/x86/libavutil.so", b"test")
    ndk = tmp_path / "toolchains/llvm/prebuilt/linux/bin"
    ndk.mkdir(parents=True)
    (ndk / "llvm-readelf").touch()
    package = "wrong.package" if cause == "package" else "org.batchconv.batchconv"

    def report(command):
        if "verify" in command:
            schemes = [
                f"Verified using {v} scheme (APK Signature Scheme {v}): {str(cause != v).lower()}"
                for v in ("v2", "v3")
            ]
            cert = ("f" if cause == "signature" else "a") * 64
            schemes.append("Signer #1 certificate SHA-256 digest: " + cert)
            if cause == "multiple":
                schemes.append("Signer #2 certificate SHA-256 digest: " + cert)
            return "\n".join(schemes)
        if "badging" in command:
            debug = "\napplication-debuggable" if cause == "debuggable" else ""
            return f"package: name='{package}' versionCode='100' versionName='1.4.0'\nsdkVersion:'24'\ntargetSdkVersion:'36'{debug}"
        if "permissions" in command:
            allowed = verifier.NOTIFICATION_PERMISSIONS | {"android.permission.INTERNET"}
            return "\n".join(f"uses-permission: name='{p}'" for p in allowed)
        return """android:networkSecurityConfig
android:allowBackup=false
android:extractNativeLibs=true
      E: service (line=72)
        A: android:name(0x01010003)="org.batchconv.bridge.ProcessingService"
        A: android:exported(0x01010010)=(type 0x12)0x0
        A: android:stopWithTask(0x0101036a)=(type 0x12)0xffffffff
        A: android:foregroundServiceType(0x01010599)=(type 0x11)0x2001
"""

    monkeypatch.setattr(verifier, "run", report)
    monkeypatch.setattr(verifier, "find_tool", lambda name, _: Path(name))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "check",
            str(apk),
            "--ndk-home",
            str(tmp_path),
            "--version-name",
            "1.4.0",
            "--release",
            "--certificate",
            "a" * (63 if cause == "malformed" else 64),
            *([] if cause == "missing" else ["--previous-code", "100" if cause == "rollback" else "0"]),
        ],
    )
    with pytest.raises(SystemExit, match=expected):
        verifier.main()


def test_low_space_after_first_pass(client, video, monkeypatch, tmp_path):
    from batchconv.jobs import runner

    request = select(client, video)
    request.update(job_type="encoder_compress_target", options={"target_size_bytes": 1000000})
    actual = runner.run_ffmpeg
    disk = runner.shutil.disk_usage

    def lose_space(*args, **kwargs):
        result = actual(*args, **kwargs)
        monkeypatch.setattr(runner.shutil, "disk_usage", lambda path: disk(path)._replace(free=1000))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(runner, "run_ffmpeg", lose_space)
        jid = client.post("/api/encoder/jobs", json=request).json["job_id"]
        status = finish(client, jid)
        assert status["status"] == "failed" and status["error_code"] == "insufficient_storage"
        assert not list((tmp_path / "work").iterdir())
        assert not list((tmp_path / "results").iterdir())
    monkeypatch.setattr(runner.shutil, "disk_usage", disk)
    again = client.post("/api/encoder/jobs", json=request)
    assert finish(client, again.json["job_id"])["status"] == "completed"


@pytest.mark.parametrize("corruption", ["overwrite", "bit_flips"])
def test_verify_damaged_second_track(tmp_path, corruption):
    from batchconv.converters import verify_media_output

    media = ff(
        tmp_path / "test.mka", "-f", "lavfi", "-i", "sine=d=2", "-map", "0:a", "-map", "0:a", "-c:a", "flac"
    )
    verify_media_output("ffmpeg", media)
    data = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_packets", "-select_streams", "a:1", "-of", "json", str(media)]
        )
    )
    packet = data["packets"][-2]
    start = int(packet["pos"]) + int(packet["size"]) // 2
    with media.open("r+b") as stream:
        stream.seek(start)
        if corruption == "overwrite":
            stream.write(bytes(128))
        else:
            # Small residual changes can be decodable but fail the FLAC frame CRC.
            pair = stream.read(2)
            assert len(pair) == 2
            stream.seek(start)
            stream.write(bytes(value ^ 1 for value in pair))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(media), "-map", "0:a:0", "-f", "null", "-"], check=True
    )
    with pytest.raises(RuntimeError, match="output_verification_failed"):
        verify_media_output("ffmpeg", media)


def test_missing_lame_and_restart(registry, tmp_path):
    from batchconv.jobs import JobManager

    view = FormatRegistry(encoders=registry.encoders - {"libmp3lame"}, decoders=registry.decoders | {"mp3"})
    assert view.get("audio_to_mp3") is None and view.get("audio_to_flac")
    settings = Settings.for_desktop(tmp_path)
    db = HistoryDatabase(settings.database_path)
    for i, state in enumerate(["queued", "processing", "paused", "cancelling"]):
        db.upsert_job(
            dict(
                job_id=f"{i:032x}",
                original_name="old.mp4",
                profile_id="video_mp4_h264_aac",
                status=state,
                created_at="t",
                updated_at="t",
                elapsed_seconds=0,
                output_bytes=0,
                progress=67,
                stage="encoding",
            )
        )
    manager = JobManager(settings, registry, db)
    try:
        for i in range(4):
            status = manager.status(f"{i:032x}")
            assert status["status"] == "failed" and status["stage"] == "interrupted"
            assert status["error_code"] == "app_restarted" and status["progress"] is None
    finally:
        manager.close()


def test_apk_audit_metadata():
    from scripts.audit_android import package_lock

    def pkg(name):
        return {"type": "library", "name": name, "version": "1.0"}

    assert package_lock({"components": [pkg("android"), pkg("flask")]}) == "flask==1.0\n"
    for items in [[], [pkg("-x")], [pkg("pkg"), pkg("pkg")]]:
        with pytest.raises(ValueError):
            package_lock({"components": items})


def test_migration_preserves_v1_and_rolls_back(tmp_path):
    import sqlite3

    # Three independent histories: valid v1, interrupted migration, future version.
    for version, broken in [(1, False), (1, True), (99, False)]:
        filename = tmp_path / f"history-{version}-{broken}.sqlite3"
        with sqlite3.connect(filename) as c:
            c.execute("CREATE TABLE jobs(job_id TEXT PRIMARY KEY, created_at TEXT, original_name TEXT)")
            c.execute("INSERT INTO jobs VALUES (?,?,?)", ("a", "date", "Лето ' 🦊.mp4"))
            if broken:
                c.execute("ALTER TABLE jobs ADD COLUMN provider TEXT")
            c.execute("PRAGMA user_version=1" if version == 1 else "PRAGMA user_version=99")
        c.close()
        if version == 99:
            with pytest.raises(RuntimeError, match="unsupported_database_version"):
                HistoryDatabase(filename)
        elif broken:
            with pytest.raises(sqlite3.OperationalError):
                HistoryDatabase(filename)
        else:
            db = HistoryDatabase(filename)
            saved = db.get_job("a")
            assert saved["original_name"] == "Лето ' 🦊.mp4" and saved["job_type"] == "convert"
            assert saved["provider"] == "local" and saved["job_metadata"] == {}
            assert HistoryDatabase(filename).get_job("a") == saved
        with sqlite3.connect(filename) as c:
            expected = 2 if version == 1 and not broken else version
            assert c.execute("PRAGMA user_version").fetchone()[0] == expected
            names = {r[1] for r in c.execute("PRAGMA table_info(jobs)")}
            assert ("job_type" in names) == (expected == 2)
            assert c.execute("SELECT original_name FROM jobs").fetchone()[0] == "Лето ' 🦊.mp4"
        c.close()


def test_two_pass_attempts_and_cancel_before_read(client, video, monkeypatch, tmp_path):
    import threading

    from batchconv.jobs import runner

    paths = []
    started = threading.Event()
    resume = threading.Event()
    original = runner.build_target_size_commands

    def watch(*args):
        paths.append(args[3])
        if len(paths) == 1:
            started.set()
            assert resume.wait(30)
        return original(*args)

    monkeypatch.setattr(runner, "build_target_size_commands", watch)
    params = select(client, video)
    params.update(job_type="encoder_compress_target", options={"target_size_bytes": 1000000})

    def submit():
        r = client.post("/api/encoder/jobs", json=params)
        assert r.status_code == 202, r.json
        return r.json["job_id"]

    first = submit()
    try:
        assert started.wait(15)
        queued = submit()
        endpoint = "/api/jobs/" + queued
        assert client.get(endpoint).json["status"] == "queued"
        assert client.post(endpoint + "/control", json={"action": "cancel"}).status_code == 200
        assert finish(client, queued)["status"] == "cancelled"
        assert client.get(endpoint + "/result").status_code == 409
        second = submit()
    finally:
        resume.set()
    for key in (first, second):
        assert finish(client, key)["status"] == "completed"
        assert client.get("/api/jobs/" + key + "/result").status_code == 200
    assert {p.parent.name for p in paths} == {first, second} and len(paths) == 2
    assert not list((tmp_path / "work").iterdir())


def test_concurrent_publish_cancel_and_zip_clear(client, video, monkeypatch, tmp_path):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from batchconv.jobs import manager as job_manager

    manager = client.application.extensions["batchconv_manager"]
    entered = threading.Event()
    release = threading.Event()
    trying = threading.Event()
    replace = job_manager.os.replace

    def publish(src, dst):
        if Path(dst).parent == tmp_path / "results":
            entered.set()
            assert release.wait(20)
        return replace(src, dst)

    monkeypatch.setattr(job_manager.os, "replace", publish)
    job = client.post("/api/encoder/jobs", json=select(client, video)).json["job_id"]

    def cancel():
        trying.set()
        return manager.control(job, "cancel")

    with ThreadPoolExecutor(max_workers=2) as pool:
        try:
            assert entered.wait(25)
            request = pool.submit(cancel)
            assert trying.wait(3)
        finally:
            release.set()
        assert request.result(timeout=10) == (False, "invalid_transition")
        assert finish(client, job)["status"] == "completed"
        result = manager.get_output(job)[0]
        saved = result.read_bytes()
        assert saved
        entered.clear()
        trying.clear()
        release.clear()
        write = zipfile.ZipFile.write

        def writing(*args, **kwargs):
            entered.set()
            assert release.wait(20)
            return write(*args, **kwargs)

        def clear():
            trying.set()
            return manager.clear_terminal_history()

        monkeypatch.setattr(zipfile.ZipFile, "write", writing)
        archive = pool.submit(manager.create_archive, [job])
        try:
            assert entered.wait(10)
            deletion = pool.submit(clear)
            assert trying.wait(3)
            assert not deletion.done() and result.is_file()
        finally:
            release.set()
        _, output = archive.result(timeout=20)
        assert deletion.result(timeout=10) == 1
        assert not result.exists()
        with zipfile.ZipFile(output) as bundle:
            assert bundle.testzip() is None and bundle.read(bundle.namelist()[0]) == saved


def test_offline_image_and_manual_job(tmp_path, video, monkeypatch):
    # Use an empty PATH and a fresh registry, including the upload and handoff routes.
    monkeypatch.setenv("PATH", str(tmp_path))
    app = create_app(Settings.for_desktop(tmp_path), api_token="local")
    try:
        with app.test_client() as c:
            c.environ_base["HTTP_X_APP_TOKEN"] = "local"
            payload = c.get("/api/formats").json
            assert not payload["ffmpeg_available"]
            assert all(p["family"] == "image" for p in payload["profiles"])
            source = io.BytesIO()
            Image.new("RGBA", (29, 17), "red").save(source, "PNG")
            source.seek(0)
            request = c.post("/api/jobs", data={"profile_id": "image_to_jpeg", "file": (source, "test.png")})
            jid = request.json["job_id"]
            assert finish(c, jid)["status"] == "completed"
            with Image.open(io.BytesIO(c.get("/api/jobs/" + jid + "/result").data)) as result:
                result.load()
                assert result.format == "JPEG" and result.size == (29, 17)
            req = select(c, video)
            assert c.post("/api/encoder/jobs", json=req).status_code >= 400
            result = c.post("/api/encoder/colab-manifest", json=req)
            assert result.status_code == 200
            assert result.json["manifest"]["source"]["name"] == video.name
            assert len(list((tmp_path / "results").iterdir())) == 1
    finally:
        app.extensions["batchconv_manager"].close()


def test_streaming_size_boundaries():
    class Stream:
        def __init__(self, size):
            self.n = size
            self.block = bytes(1024 * 1024)

        def read(self, n):
            size = min(n, self.n, len(self.block))
            self.n -= size
            return self.block[:size]

    assert describe_source("a.mp4", Stream(524288000))["size_bytes"] == 524288000
    with pytest.raises(ValueError, match="file_too_large"):
        describe_source("a.mp4", Stream(524288001))


@pytest.mark.parametrize("key", ["unexpected", "container"])
def test_schema_and_worker_reject_malformed_v1(video, key):
    from colab.encoder_worker import check_schema, validate_manifest

    with video.open("rb") as stream:
        desc = describe_source(video.name, stream)
    req = build_colab_manifest(video.name, desc["size_bytes"], "encoder_compatibility", {}, desc["sha256"])
    if key == "unexpected":
        req["job"]["unknown"] = True
    else:
        req["job"]["output_extension"] = "mkv"
    for check in [lambda: check_schema(req, 1), lambda: validate_manifest(req, video)]:
        with pytest.raises(WorkerError):
            check()


def test_refuse_substituted_valid_video(client, video, monkeypatch, tmp_path):
    import shutil

    from batchconv.jobs import runner

    params = select(client, video)
    params["options"] = {"resolution": "source"}
    wrong = ff(
        tmp_path / "wrong.mp4", "-i", str(video), "-vf", "scale=160:90", "-c:v", "libx264", "-c:a", "copy"
    )

    def substitute(*args, **kwargs):
        shutil.copyfile(wrong, args[2])

    monkeypatch.setattr(runner, "run_ffmpeg", substitute)
    key = client.post("/api/encoder/jobs", json=params).json["job_id"]
    status = finish(client, key)
    assert status["status"] == "failed" and status["error_code"] == "output_verification_failed"
    assert client.get("/api/jobs/" + key + "/result").status_code == 409
    assert not list((tmp_path / "results").iterdir())


@pytest.mark.parametrize("angle,dimensions", [(0, (1920, 1080)), (-90, (1080, 1920))])
def test_4k_orientation_sound_and_seek(tmp_path, angle, dimensions):
    original = ff(
        tmp_path / "4k.mp4",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=3840x2160:r=12:d=1,drawbox=x=0:y=0:w=iw:h=ih/4:color=red:t=fill",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=880:duration=1",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "ultrafast",
        "-c:a",
        "aac",
    )
    src = ff(tmp_path / "phone.mp4", "-display_rotation:v:0", str(angle), "-i", str(original), "-c", "copy")
    with src.open("rb") as content:
        description = describe_source(src.name, content)
    manifest = build_colab_manifest(
        src.name, src.stat().st_size, "encoder_compatibility", {}, description["sha256"]
    )
    report = run_encoder(manifest, src, tmp_path)
    path = Path(report["output_path"])
    analysis = analyze_video(path, path.name)
    video = analysis["video"]
    assert video["codec"] == "h264" and video["rotation"] == 0
    assert (video["width"], video["height"]) == dimensions
    assert [a["codec"] for a in analysis["audio"]] == ["aac"]
    # After a clockwise rotation the red band must be on the right.
    for timestamp in ("0.08", "0.65"):
        frame = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                timestamp,
                "-i",
                str(path),
                "-frames:v",
                "1",
                "-vf",
                "scale=80:80",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "-",
            ],
            timeout=30,
        )
        with Image.open(io.BytesIO(frame)) as image:
            assert image.getpixel((72, 40) if angle else (40, 8))[0] > 215
            assert image.getpixel((40, 8) if angle else (72, 40))[0] < 30


def test_sar_round_reference(tmp_path):
    from PIL import ImageDraw

    picture = Image.new("RGB", (720, 576), "black")
    ImageDraw.Draw(picture).ellipse((240, 160, 479, 415), fill="white")
    picture.save(tmp_path / "circle.png")
    src = ff(
        tmp_path / "sar.mp4",
        "-loop",
        "1",
        "-i",
        str(tmp_path / "circle.png"),
        "-t",
        "0.3",
        "-vf",
        "setsar=16/15",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
    )
    with src.open("rb") as content:
        d = describe_source(src.name, content)
    out = run_encoder(
        build_colab_manifest(src.name, d["size_bytes"], "encoder_compatibility", {}, d["sha256"]),
        src,
        tmp_path,
    )
    frame = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            out["output_path"],
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-",
        ],
        timeout=30,
    )
    with Image.open(io.BytesIO(frame)) as image:
        left, top, right, bottom = image.convert("L").point(lambda v: 255 if v > 128 else 0).getbbox()
        assert abs(right - left - (bottom - top)) <= 2
        assert image.size == (720, 540)


def test_broken_pass_stats_never_start_second_pass(monkeypatch, client, video, tmp_path):
    from batchconv.jobs import runner

    actual = runner.run_ffmpeg
    calls = []

    def truncate(*args, **kwargs):
        command = kwargs["command_override"]
        calls.append(command[command.index("-pass") + 1])
        result = actual(*args, **kwargs)
        prefix = command[command.index("-passlogfile") + 1]
        Path(prefix + "-0.log").write_bytes(b"#options: missing\nin:0 out:0 type:I")
        return result

    params = select(client, video)
    params.update(job_type="encoder_compress_target", options={"target_size_bytes": 1000000})
    with monkeypatch.context() as patch:
        patch.setattr(runner, "run_ffmpeg", truncate)
        jid = client.post("/api/encoder/jobs", json=params).json["job_id"]
        status = finish(client, jid)
        assert status["status"] == "failed" and status["error_code"] == "pass_stats_invalid"
        assert calls == ["1"]
        assert not list((tmp_path / "work").iterdir())
        assert not list((tmp_path / "results").iterdir())
    retry = client.post("/api/encoder/jobs", json=params)
    assert finish(client, retry.json["job_id"])["status"] == "completed"


def test_pass_stats_codec_matrix(tmp_path):
    from batchconv.encoder import check_pass_stats

    for name in ["mpeg4", "libx264"]:
        prefix = tmp_path / name
        with pytest.raises(EncoderError, match="pass_stats_invalid"):
            check_pass_stats(prefix, name)
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=160x96:d=0.25",
                "-c:v",
                name,
                "-b:v",
                "100000",
                "-pass",
                "1",
                "-passlogfile",
                str(prefix),
                "-an",
                "-f",
                "null",
                "-",
            ],
            timeout=30,
            check=True,
        )
        check_pass_stats(prefix, name)


def test_cover_before_movie(monkeypatch, video, registry):
    from batchconv import encoder

    original = encoder._probe_with_ffprobe

    def cover_first(*args):
        measured = original(*args)
        for entry in measured["streams"]:
            entry["index"] += 1
        measured["streams"].insert(
            0,
            {
                "codec_type": "video",
                "codec_name": "mjpeg",
                "index": 0,
                "width": 400,
                "height": 400,
                "disposition": {"attached_pic": 1},
            },
        )
        return measured

    monkeypatch.setattr(encoder, "_probe_with_ffprobe", cover_first)
    analysis = analyze_video(video, video.name)
    assert analysis["video"]["index"] == 1 and analysis["video"]["width"] == 320
    for mode in ("encoder_compatibility", "encoder_remux", "encoder_compress_quality"):
        profile, _ = build_encoder_profile(registry, analysis, mode, {})
        assert profile.ffmpeg_args[profile.ffmpeg_args.index("-map") + 1] == "0:1"


@pytest.mark.parametrize("transfer", ["smpte2084", "arib-std-b67"])
def test_hdr_policy_real_metadata(transfer, registry, monkeypatch, tmp_path):
    src = ff(
        tmp_path / "hdr.mp4",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=160x96:r=15:d=0.3",
        "-c:v",
        "libx264",
        "-x264-params",
        f"colorprim=bt2020:transfer={transfer}:colormatrix=bt2020nc",
    )
    data = analyze_video(src, src.name)
    assert data["is_hdr"] and data["video"]["color_transfer"] == transfer
    with pytest.raises(EncoderError, match="hdr_requires_explicit_policy"):
        build_encoder_profile(registry, data, "encoder_compatibility", {})
    from batchconv.encoder import detect_encoder_filters

    if {"tonemap", "zscale"}.issubset(detect_encoder_filters(registry.ffmpeg_path)):
        with src.open("rb") as stream:
            d = describe_source(src.name, stream)
        plan = build_colab_manifest(
            src.name, d["size_bytes"], "encoder_compatibility", {"hdr_to_sdr": True}, d["sha256"]
        )
        report = run_encoder(plan, src, tmp_path)
        out = analyze_video(Path(report["output_path"]), "sdr.mp4")
        assert not out["is_hdr"] and out["video"]["color_transfer"] == "bt709"
    monkeypatch.setattr("batchconv.encoder.detect_encoder_filters", lambda _: {"scale", "format", "fps"})
    with pytest.raises(EncoderError, match="hdr_tonemap_unavailable"):
        build_encoder_profile(registry, data, "encoder_compatibility", {"hdr_to_sdr": True})
    remux, _ = build_encoder_profile(registry, data, "encoder_remux", {})
    assert "copy" in remux.ffmpeg_args


@pytest.mark.parametrize("vfr", [False, True])
def test_source_timestamps_and_sound(tmp_path, vfr):
    import array

    src = ff(
        tmp_path / "time.mp4",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=320x180:r=30000/1001:d=3",
        "-f",
        "lavfi",
        "-i",
        "aevalsrc=if(lt(mod(t\\,1)\\,0.02)\\,0.8*sin(2*PI*700*t)\\,0):duration=3:sample_rate=48000",
        "-vf",
        "select=not(eq(mod(n\\,5)\\,3))" if vfr else "null",
        "-fps_mode",
        "passthrough",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
    )
    with src.open("rb") as content:
        d = describe_source(src.name, content)
    out = run_encoder(
        build_colab_manifest(src.name, d["size_bytes"], "encoder_compatibility", {}, d["sha256"]),
        src,
        tmp_path,
    )
    dst = Path(out["output_path"])

    def timeline(path):
        info = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_frames",
                    "-select_streams",
                    "V:0",
                    "-show_entries",
                    "frame=best_effort_timestamp_time",
                    "-of",
                    "json",
                    str(path),
                ]
            )
        )
        return [float(frame["best_effort_timestamp_time"]) for frame in info["frames"]]

    def impulses(path):
        pcm = array.array("h")
        pcm.frombytes(
            subprocess.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    str(path),
                    "-map",
                    "0:a:0",
                    "-ar",
                    "48000",
                    "-ac",
                    "1",
                    "-f",
                    "s16le",
                    "-",
                ]
            )
        )
        return [
            next(i for i in range(max(0, sec * 48000 - 5000), sec * 48000 + 5000) if abs(pcm[i]) > 12000)
            for sec in (0, 1, 2)
        ]

    before, after = timeline(src), timeline(dst)
    assert len(before) == len(after)
    assert max(abs(a - b) for a, b in zip(before, after, strict=True)) < 0.001
    assert (max(b - a for a, b in zip(after[:-1], after[1:], strict=True)) > 0.05) == vfr
    assert max(abs(a - b) for a, b in zip(impulses(src), impulses(dst), strict=True)) < 480


@pytest.mark.parametrize(
    "width,height,preset,expected",
    [
        (3840, 2160, "1080p", (1920, 1080)),
        (2160, 3840, "720p", (720, 1280)),
        (1440, 1440, "480p", (480, 480)),
        (2160, 3840, "360p", (360, 640)),
        (853, 479, "source", (852, 478)),
        (320, 180, "source", (320, 180)),
    ],
)
def test_size_preview_matches_plan(width, height, preset, expected, registry):
    from batchconv.encoder import resolution_choices

    analysis = {"video": {"display_width": width, "display_height": height}}
    choices = resolution_choices(analysis)
    assert choices[preset] == expected
    assert len(set(choices.values())) == len(choices)
    assert all(w <= width and h <= height for w, h in choices.values())
    if width == 320:
        assert list(choices) == ["source"]
    for value, size in choices.items():
        _, plan = build_encoder_profile(registry, analysis, "encoder_compatibility", {"resolution": value})
        assert (plan["options"]["output_width"], plan["options"]["output_height"]) == size
    assert resolution_choices(None) == {}


@pytest.mark.parametrize("preset", ["480p", "360p"])
def test_new_resolution_real_output_and_colab(client, tmp_path, preset):
    from batchconv.handoff import batch, encoder_item
    from colab.encoder_worker import check_schema

    clip = ff(
        tmp_path / "vertical.mp4",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=720x1280:r=10:d=0.5",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
    )
    response = client.post("/api/encoder/analyze", data={"file": (io.BytesIO(clip.read_bytes()), clip.name)})
    assert response.status_code == 200
    data = response.json
    assert "1080p" not in data["resolutions"] and "720p" not in data["resolutions"]
    size = data["resolutions"][preset]
    assert size == ([480, 854] if preset == "480p" else [360, 640])
    mode = "encoder_compatibility"
    opts = {"resolution": preset}
    r = client.post(
        "/api/encoder/jobs",
        json={"input_id": data["input_id"], "original_name": clip.name, "job_type": mode, "options": opts},
    )
    assert r.status_code == 202, r.json
    jid = r.json["job_id"]
    assert finish(client, jid)["status"] == "completed"
    out = tmp_path / "received.mp4"
    out.write_bytes(client.get(f"/api/jobs/{jid}/result").data)
    video = analyze_video(out, out.name)["video"]
    assert [video["width"], video["height"]] == size
    src = describe_source(clip.name, io.BytesIO(clip.read_bytes()))
    job = build_colab_manifest(clip.name, clip.stat().st_size, mode, opts, src["sha256"])
    check_schema(job, 1)
    check_schema(batch([encoder_item(src, mode, opts)], "ru"), 2)
    result = run_encoder(job, clip, tmp_path)
    assert [result["output"]["width"], result["output"]["height"]] == size


@pytest.mark.parametrize(
    "fault,code,http",
    [
        (MemoryError, "insufficient_memory", 503),
        (lambda: OSError(12, "private allocator detail"), "insufficient_memory", 503),
        (lambda: OSError(28, "private storage detail"), "insufficient_storage", 507),
    ],
)
def test_resource_failure_recovery(fault, code, http, client, video, monkeypatch, tmp_path):
    from batchconv.jobs import runner

    def fail(*args, **kwargs):
        raise fault()

    initial = video.read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr("batchconv.api.analyze_video", fail)
        reply = client.post("/api/encoder/analyze", data={"file": (io.BytesIO(initial), video.name)})
        assert reply.status_code == http and reply.json == {"error": code}
        assert not list((tmp_path / "imports").iterdir())
    req = select(client, video)
    with monkeypatch.context() as patch:
        patch.setattr(runner, "run_ffmpeg", fail)
        job = client.post("/api/encoder/jobs", json=req).json["job_id"]
        record = finish(client, job)
        assert record["status"] == "failed" and record["error_code"] == code
        assert "private " not in str(record)
        assert client.get(f"/api/jobs/{job}/result").status_code == 409
        assert not list((tmp_path / "work").iterdir())
        assert not list((tmp_path / "results").iterdir())
    retry = client.post("/api/encoder/jobs", json=req).json["job_id"]
    assert finish(client, retry)["status"] == "completed"
    url = f"/api/jobs/{retry}/result"
    good = client.get(url).data
    with monkeypatch.context() as patch:
        patch.setattr(zipfile.ZipFile, "write", fail)
        reply = client.post("/api/archives", json={"job_ids": [retry]})
        assert reply.status_code == http and reply.json == {"error": code}
        assert not list((tmp_path / "archives").iterdir())
    assert client.get(url).data == good and good
    assert client.post("/api/archives", json={"job_ids": [retry]}).status_code == 201
    assert video.read_bytes() == initial


def test_encoder_space_boundary(client, video, monkeypatch, tmp_path):
    import shutil

    size = video.stat().st_size
    free = shutil.disk_usage(tmp_path)
    for offset, expected in ((-1, 507), (0, 200), (1, 200)):
        monkeypatch.setattr(
            shutil, "disk_usage", lambda path, offset=offset: free._replace(free=1024 + size + offset)
        )
        with video.open("rb") as stream:
            reply = client.post("/api/encoder/analyze", data={"file": (stream, video.name)})
        assert reply.status_code == expected, reply.json
        if offset == -1:
            assert reply.json["error"] == "insufficient_storage"
            assert not list((tmp_path / "imports").iterdir())


@pytest.mark.parametrize("two_pass", [False, True])
def test_damaged_source_never_publishes_result(tmp_path, client, two_pass):
    src = ff(
        tmp_path / "damaged.mp4",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=240x160:d=2:r=15",
        "-c:v",
        "libx264",
        "-movflags",
        "+faststart",
    )
    packets = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_packets", "-select_streams", "v:0", "-of", "json", str(src)]
        )
    )["packets"]
    pkt = packets[len(packets) // 2]
    with src.open("r+b") as file:
        file.seek(int(pkt["pos"]))
        file.write(bytes(int(pkt["size"])))
    damaged = src.read_bytes()
    req = select(client, src)
    if two_pass:
        req.update(job_type="encoder_compress_target", options={"target_size_bytes": 1000000})
    job = client.post("/api/encoder/jobs", json=req).json["job_id"]
    result = finish(client, job)
    assert result["status"] == "failed" and result["error_code"] == "ffmpeg_failed"
    assert client.get(f"/api/jobs/{job}/result").status_code == 409
    assert not list((tmp_path / "work").iterdir()) and not list((tmp_path / "results").iterdir())
    assert src.read_bytes() == damaged


@pytest.mark.parametrize("transfer", ["smpte2084", "arib-std-b67"])
def test_real_10bit_hdr_to_sdr(tmp_path, registry, transfer, monkeypatch):
    from batchconv.encoder import detect_encoder_filters

    if not {"zscale", "tonemap"}.issubset(detect_encoder_filters(registry.ffmpeg_path)):
        pytest.fail("Requires zscale and tonemap in reference FFmpeg")
    src = ff(
        tmp_path / "ten.mp4",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=320x180:d=1:r=24",
        "-pix_fmt",
        "yuv420p10le",
        "-c:v",
        "libx265",
        "-x265-params",
        f"pools=none:frame-threads=2:log-level=error:colorprim=bt2020:transfer={transfer}:colormatrix=bt2020nc",
        "-color_primaries",
        "bt2020",
        "-color_trc",
        transfer,
        "-colorspace",
        "bt2020nc",
    )
    v = analyze_video(src, src.name)
    assert v["is_hdr"] and v["video"]["pixel_format"] == "yuv420p10le"
    with src.open("rb") as file:
        d = describe_source(src.name, file)
    plan = build_colab_manifest(
        src.name, d["size_bytes"], "encoder_compatibility", {"hdr_to_sdr": True}, d["sha256"]
    )
    output = Path(run_encoder(plan, src, tmp_path / "exports")["output_path"])
    data = analyze_video(output, output.name)
    assert not data["is_hdr"] and data["video"]["color_transfer"] == "bt709"
    assert data["video"]["pixel_format"] == "yuv420p"
    monkeypatch.setattr("batchconv.encoder.detect_encoder_filters", lambda _: set())
    with pytest.raises(EncoderError, match="hdr_tonemap_unavailable"):
        build_encoder_profile(registry, v, "encoder_compatibility", {"hdr_to_sdr": True})


def test_invalid_provider_never_causes_server_error(client, video):
    body = select(client, video)
    native = {"import_id": body["input_id"], "original_name": video.name}
    for bad in ([], {}, None, False, "unknown"):
        result = client.post("/api/encoder/analyze/import", json={**native, "provider": bad})
        assert result.status_code == 415 and result.json["error"] == "invalid_provider"
    assert client.post("/api/encoder/analyze/import", json=native).status_code == 200


def test_ambiguous_or_excessive_requests_never_start_work(client, video, monkeypatch):
    body = select(client, video)
    manager = client.application.extensions["batchconv_manager"]
    monkeypatch.setattr(manager, "enqueue", lambda *a, **kw: pytest.fail("unexpected enqueue"))
    prefix = json.dumps({k: v for k, v in body.items() if k != "options"})[:-1] + ","
    invalid = (
        '"options":{"fps":24,"fps":25}',
        '"options":null,"options":{}',
        '"options":{"fps":1e400}',
        '"options":{"fps":NaN}',
        '"options":{"fps":Infinity}',
        '"options":{"fps":-Infinity}',
        '"options":{"fps":30.0}',
        '"options":{"fps":' + "9" * 1000 + "}",
        '"options":' + "[" * 1200 + "]" * 1200,
        '"options":{"quality_preset":"\\ud800"}',
        '"unknown":true',
    )
    for suffix in invalid:
        for url in ("/api/encoder/jobs", "/api/encoder/colab-manifest"):
            result = client.post(url, data=prefix + suffix + "}", content_type="application/json")
            assert result.status_code == 400 and result.is_json, suffix[:50]
    invalid_fields = (
        {"allow_mpeg4": 1}, {"original_name": [video.name]}, {"client_request_id": False},
        {"import_id": "a" * 32},
    )
    for fields in invalid_fields:
        result = client.post("/api/encoder/jobs", json={**body, **fields})
        assert result.status_code == 400
    key = body["input_id"]
    assert not manager.imports.entries[key].holders
    assert manager.imports.path(key).read_bytes() == video.read_bytes()
    assert not client.application.extensions["batchconv_database"].list_jobs()


def test_json_request_limits_and_authorization(client, video):
    body = select(client, video)
    url = "/api/encoder/colab-manifest"
    raw = json.dumps(body).encode().ljust(64 * 1024)
    opts = {"content_type": "application/json"}
    assert client.post(url, data=raw, **opts).status_code == 200
    assert client.post(url, data=raw + b" ", **opts).status_code == 413
    assert client.post(url, data=raw, content_type="text/plain").status_code == 400
    assert client.post(url, data=b'{"a":"\xff"}', **opts).status_code == 400
    assert client.post(url, data=raw + b" ", headers={"X-App-Token": "bad"}, **opts).status_code == 401
    assert client.post("/api/archives", json={"job_ids": ["a" * 32], "extra": None}).status_code == 400
    assert client.post("/api/jobs/unknown/control", json={"action": "pause", "extra": 0}).status_code == 400


def test_batch_json_rejects_duplicate_fields_and_bad_types(client, video):
    uri = "/api/handoffs/colab"
    for item in (
        '"job_type":"encoder_lossless","job_type":"encoder_compatibility"',
        '"job_type":"encoder_compatibility","options":{"fps":24,"fps":25}',
        '"job_type":"encoder_compatibility","import_id":[]',
        '"job_type":"encoder_compatibility","name":false',
    ):
        metadata = '{"locale":"en","items":[{' + item + '}]}'
        with video.open("rb") as source:
            result = client.post(uri, data={"request": metadata, "0": (source, video.name)})
        assert result.status_code == 400 and result.json["error"] == "invalid_manifest"
    valid = '{"locale":"en","items":[{"job_type":"encoder_compatibility"}]}'
    for size, status in [(256 * 1024, 200), (256 * 1024 + 1, 400)]:
        with video.open("rb") as source:
            result = client.post(uri, data={"request": valid.ljust(size), "0": (source, video.name)})
        assert result.status_code == status


@pytest.mark.parametrize("stem", ["a" * 176, "a" * 177, "a" * 180, "а" * 90 + "abc", "я" * 125])
def test_portable_name_boundaries(client, video, tmp_path, stem):
    from colab.encoder_worker import validate_manifest

    name = stem + ".mp4"
    body = video.read_bytes()
    res = client.post(
        "/api/encoder/analyze", data={"provider": "colab_notebook", "file": (io.BytesIO(body), name)}
    )
    assert res.status_code == 200
    key = res.json["input_id"]
    first = client.post(
        "/api/encoder/colab-manifest",
        json=dict(
            input_id=key,
            original_name=res.json["original_name"],
            job_type="encoder_compatibility",
            options={},
        ),
    )
    second = client.post(
        "/api/handoffs/colab",
        data={
            "request": json.dumps(
                dict(locale="en", items=[dict(import_id=key, name=name, profile_id="video_mp4_h264_aac")])
            )
        },
    )
    if len(name) > 180:
        for reply in [first, second]:
            assert reply.status_code == 400 and reply.json["error"] == "handoff_filename"
        return
    assert first.status_code == second.status_code == 200
    assert second.json["manifest"]["items"][0]["source"]["name"] == name
    original = tmp_path / name
    original.write_bytes(body)
    assert validate_manifest(first.json["manifest"], original)["source_name"] == name


def test_v2_exact_names_and_partial_zip(tmp_path, client):
    one, two = tmp_path / "first.png", tmp_path / "second.png"
    Image.new("RGB", (18, 21), "green").save(one)
    two.write_bytes(one.read_bytes())
    form = {"request": json.dumps({"items": [dict(profile_id="image_to_png")] * 2, "locale": "en"})}
    for i, source in enumerate([one, two]):
        form[str(i)] = (io.BytesIO(source.read_bytes()), source.name)
    doc = client.post("/api/handoffs/colab", data=form).json["manifest"]
    success = run_batch(doc, [two, one], tmp_path)
    assert all(e["status"] == "completed" for e in success["items"])
    renamed = one.rename(tmp_path / "renamed.png")
    partial = run_batch(doc, [two, renamed], tmp_path)
    assert partial["items"][0]["error"] == "source_checksum_mismatch"
    assert partial["items"][1]["status"] == "completed"
    with zipfile.ZipFile(partial["zip"]) as archive:
        assert len(archive.namelist()) == 1 and archive.testzip() is None
    assert not run_batch(doc, [renamed], tmp_path).get("zip")


@pytest.mark.parametrize("interrupted", [False, True])
def test_native_analysis_holds_input_until_success_or_error(client, video, tmp_path, monkeypatch, interrupted):
    from batchconv.encoder import EncoderError

    key = "f" * 32
    source = tmp_path / "imports" / key / "source.bin"
    source.parent.mkdir()
    source.write_bytes(video.read_bytes())
    app = client.application
    service = app.extensions["batchconv_service"]
    analyze = service.analyze
    seen = []

    def delete_while_reading(path, name):
        assert path == source and name == video.name
        other = app.test_client()
        response = other.delete("/api/imports/" + key, headers={"X-App-Token": app.config["APP_TOKEN"]})
        assert response.json == {"status": "pending_delete"}
        assert path.read_bytes() == video.read_bytes()
        seen.append(name)
        if interrupted:
            raise EncoderError("invalid_media_file")
        return analyze(path, name)

    monkeypatch.setattr(service, "analyze", delete_while_reading)
    payload = {"import_id": key, "original_name": video.name}
    response = client.post("/api/encoder/analyze/import", json=payload)
    assert response.status_code == (415 if interrupted else 200)
    assert seen == [video.name] and not source.parent.exists()
    assert key not in service.manager.imports.entries
    assert client.post("/api/encoder/analyze/import", json=payload).status_code == 404


@pytest.mark.parametrize("action", ["resume", "cancel"])
def test_notification_controls_real_first_pass(action, client, video, monkeypatch):
    import os
    import signal
    from unittest.mock import Mock

    from batchconv.jobs import runner
    from batchconv.services.notifications import NotificationMonitor

    service = client.application.extensions["batchconv_service"]
    sink = Mock()
    sink.takeAction.return_value = None
    monitor = NotificationMonitor(service, sink)
    real = runner.run_ffmpeg

    def start(*args, **kwargs):
        args = list(args)
        if kwargs.get("progress_offset") == 0:
            register = args[8]

            def stopped(process):
                os.kill(process.pid, signal.SIGSTOP)
                register(process)

            args[8] = stopped
        return real(*args, **kwargs)

    monkeypatch.setattr(runner, "run_ffmpeg", start)
    payload = select(client, video)
    payload.update(job_type="encoder_compress_target", options={"target_size_bytes": 1000000})
    jid = client.post("/api/encoder/jobs", json=payload).json["job_id"]
    assert service.manager.work_available.wait(2)
    limit = time.monotonic() + 20
    while not service.status(jid)["can_pause"] and time.monotonic() < limit:
        time.sleep(0.03)
    assert monitor.refresh()
    args = sink.present.call_args.args
    assert args[:3] == (jid, "encoder", "processing") and args[-3:] == (True, False, True)
    sink.takeAction.return_value = "pause"
    assert monitor.refresh()
    assert sink.present.call_args.args[-3:] == (False, True, True)
    assert client.get(f"/api/jobs/{jid}").json["status"] == "paused"
    sink.takeAction.return_value = action
    monitor.refresh()
    sink.takeAction.assert_called_with(jid)
    assert finish(client, jid)["status"] == ("completed" if action == "resume" else "cancelled")
    assert not monitor.refresh()
    sink.hide.assert_called()
    sink.cancelSeries.assert_not_called()


@pytest.fixture(scope="module")
def progress_clip(tmp_path_factory):
    # Allow FFmpeg to reach its 99.5% cap despite the final frame timestamp lag.
    return ff(
        tmp_path_factory.mktemp("progress") / "clip.mp4",
        "-f",
        "lavfi",
        "-i",
        "color=size=128x72:r=60:d=16",
        "-c:v",
        "libx264",
    )


@pytest.mark.parametrize("module", ["converter", "encoder"])
@pytest.mark.parametrize("outcome", ["completed", "cancelled", "failed"])
def test_notification_during_verification(client, progress_clip, monkeypatch, module, outcome):
    from unittest.mock import Mock

    from batchconv.jobs import runner
    from batchconv.services.notifications import NotificationMonitor

    service = client.application.extensions["batchconv_service"]
    sink = Mock()
    sink.takeAction.return_value = None
    monitor = NotificationMonitor(service, sink)
    verify = runner.verify_media_output
    notices = []

    def observe(*args, **kwargs):
        # Sample at the verification boundary, independent of the monitor's polling interval.
        monitor.refresh()
        notices.append(sink.present.call_args.args)
        if outcome == "cancelled":
            sink.takeAction.return_value = "cancel"
            monitor.refresh()
        elif outcome == "failed":
            raise ValueError("output_verification_failed")
        return verify(*args, **kwargs)

    monkeypatch.setattr(runner, "verify_media_output", observe)
    if module == "encoder":
        reply = client.post("/api/encoder/jobs", json=select(client, progress_clip))
    else:
        with progress_clip.open("rb") as source:
            reply = client.post(
                "/api/jobs",
                data={"file": (source, progress_clip.name), "profile_id": "video_mp4_h264_aac"},
            )
    jid = reply.json["job_id"]
    result = finish(client, jid)
    assert result["status"] == outcome
    assert result["progress"] == (100 if outcome == "completed" else None)
    assert len(notices) == 1
    job, tool, status, percent, pause, resume, cancel = notices[0]
    assert (job, tool, status) == (jid, module, "processing")
    assert (pause, resume, cancel) == (False, False, True)
    assert 0 <= percent < 100
    assert not monitor.refresh()
    sink.hide.assert_called()

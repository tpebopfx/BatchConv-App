import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from colab.encoder_worker import WorkerError, run_encoder, validate_manifest


def make_manifest(source: Path, job_type: str = "encoder_compress_quality", **overrides):
    options = {
        "resolution": "source",
        "fps": "source",
        "quality_preset": "high",
        "speed_preset": "fastest",
        "audio_bitrate": 128000,
        "hdr_to_sdr": False,
        "preserve_metadata": True,
    }
    options.update(overrides)
    return {
        "schema_version": 1,
        "created_by": "BatchConv",
        "provider": "colab_notebook_manual_handoff",
        "source": {
            "name": source.name,
            "size_bytes": source.stat().st_size,
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        },
        "job": {
            "type": job_type,
            "output_extension": "mkv" if job_type in {"encoder_lossless", "encoder_remux"} else "mp4",
        },
        "options": options,
        "plan": {"quality_mode": "test", "lossless": False, "warnings": []},
        "notebook_url": "https://colab.research.google.com/#create=true",
    }


def create_video(path: Path, *, duration: int = 2, size: str = "320x180", video_bitrate: str = "900k"):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg is not installed")
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size={size}:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=880:sample_rate=48000",
            "-t",
            str(duration),
            "-c:v",
            "libx264",
            "-b:v",
            video_bitrate,
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            str(path),
        ],
        check=True,
        timeout=60,
    )


def test_manifest_preserves_unicode_punctuation_filename(tmp_path):
    source = tmp_path / "тест [clip] (01).mp4"
    source.write_bytes(b"not a real video, signature is irrelevant to manifest checks")
    manifest = make_manifest(source)
    assert validate_manifest(manifest, source)["source_name"] == source.name


@pytest.mark.parametrize(
    "name", ["../clip.mp4", "folder/clip.mp4", "folder\\clip.mp4", "..", "bad\nname.mp4"]
)
def test_manifest_rejects_path_or_control_characters(tmp_path, name):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"x")
    manifest = make_manifest(source)
    manifest["source"]["name"] = name
    with pytest.raises(WorkerError):
        validate_manifest(manifest, source)


def test_manifest_rejects_wrong_size_provider_and_output_container(tmp_path):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"x")
    manifest = make_manifest(source)
    manifest["source"]["size_bytes"] += 1
    with pytest.raises(WorkerError, match="size"):
        validate_manifest(manifest, source)
    manifest = make_manifest(source)
    manifest["source"]["sha256"] = "0" * 64
    with pytest.raises(WorkerError, match="checksum"):
        validate_manifest(manifest, source)
    manifest = make_manifest(source)
    manifest["provider"] = "remote_server"
    with pytest.raises(WorkerError, match="provider"):
        validate_manifest(manifest, source)
    manifest = make_manifest(source)
    manifest["job"]["output_extension"] = "avi"
    with pytest.raises(WorkerError, match="container"):
        validate_manifest(manifest, source)


def test_colab_worker_quality_encode_and_decode_verification(tmp_path):
    if not shutil.which("ffprobe"):
        pytest.skip("ffprobe is not installed")
    source = tmp_path / "source.mp4"
    create_video(source)
    manifest = make_manifest(source, resolution="720p")
    result = run_encoder(manifest, source, tmp_path / "out")
    output = Path(result["output_path"])
    assert output.is_file() and output.stat().st_size > 0
    assert result["output"]["width"] == 320
    assert result["output"]["height"] == 180
    assert result["warnings"]


def test_colab_worker_remux_preserves_stream_codec(tmp_path):
    if not shutil.which("ffprobe"):
        pytest.skip("ffprobe is not installed")
    source = tmp_path / "source.mp4"
    create_video(source)
    manifest = make_manifest(source, "encoder_remux")
    result = run_encoder(manifest, source, tmp_path / "out")
    assert Path(result["output_path"]).suffix == ".mkv"
    assert result["input"]["codec"] == result["output"]["codec"]
    assert result["output_bytes"] > 0


def test_colab_worker_target_size_runs_two_pass_and_reports_actual_deviation(tmp_path):
    if not shutil.which("ffprobe"):
        pytest.skip("ffprobe is not installed")
    source = tmp_path / "source.mp4"
    create_video(source, duration=5, size="640x360", video_bitrate="2200k")
    manifest = make_manifest(source, "encoder_compress_target", target_size_bytes=1_000_000)
    result = run_encoder(manifest, source, tmp_path / "out")
    assert result["target_size_bytes"] == 1_000_000
    assert result["output_bytes"] > 0
    assert result["target_deviation_percent"] is not None
    assert Path(result["output_path"]).is_file()


def test_generated_manifest_matches_published_json_schema():
    from jsonschema import Draft202012Validator

    from batchconv.encoder import build_colab_manifest

    schema = json.loads(Path("colab/job_manifest.schema.json").read_text(encoding="utf-8"))
    manifest = build_colab_manifest(
        "clip.mp4", 123456, "encoder_compress_target", {"target_size_bytes": 2_000_000}, "a" * 64
    )
    errors = sorted(Draft202012Validator(schema).iter_errors(manifest), key=lambda error: list(error.path))
    assert not errors, errors


def test_target_size_worker_does_not_reserve_audio_bitrate_for_silent_video(tmp_path):
    if not shutil.which("ffprobe"):
        pytest.skip("ffprobe is not installed")
    source = tmp_path / "silent.mp4"
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg is not installed")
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
            "12",
            "-c:v",
            "libx264",
            "-b:v",
            "350k",
            "-an",
            "-movflags",
            "+faststart",
            str(source),
        ],
        check=True,
        timeout=45,
    )
    manifest = make_manifest(source, "encoder_compress_target", target_size_bytes=1_000_000)
    result = run_encoder(manifest, source, tmp_path / "out")
    assert result["output_bytes"] > 0
    assert result["output"].get("codec")


def test_provider_and_worker_reject_the_same_invalid_v1_documents(tmp_path):
    from copy import deepcopy

    from batchconv.compute import ColabNotebookProvider

    source = tmp_path / "клип.mp4"
    source.write_bytes(b"synthetic manifest fixture")
    original = make_manifest(source)
    provider = ColabNotebookProvider()

    def reject(doc):
        with pytest.raises(ValueError):
            provider.build_handoff(doc)
        with pytest.raises(WorkerError):
            validate_manifest(doc, source)

    for name in (None, "options", "source", "job", "plan"):
        section = original[name] if name else original
        for key in [*section, "unknown"]:
            doc = deepcopy(original)
            dst = doc[name] if name else doc
            if key == "unknown":
                dst[key] = True
            else:
                del dst[key]
            reject(doc)

    for key, bad in (
        ("schema_version", True),
        ("schema_version", 1.0),
        ("provider", "other"),
        ("created_by", "other"),
        ("notebook_url", "https://example.org/"),
        ("source.name", "../clip.mp4"),
        ("source.size_bytes", True),
        ("source.size_bytes", 524288001),
        ("source.size_bytes", str(source.stat().st_size)),
        ("job.type", []),
        ("job.output_extension", "avi"),
        ("options", None),
        ("options", []),
        ("options", 0),
        ("options", False),
        ("options", ""),
        ("options.fps", []),
        ("options.fps", 30.0),
        ("options.resolution", {}),
        ("options.audio_bitrate", float("nan")),
        ("options.fps", float("inf")),
        ("plan.lossless", 0),
        ("plan.warnings", ["x" * 501]),
        ("plan.warnings", [False]),
    ):
        doc = deepcopy(original)
        group, _, field = key.rpartition(".")
        (doc[group] if group else doc)[field] = bad
        reject(doc)
    rebuilt = provider.build_handoff(original)
    assert rebuilt["plan"] != original["plan"]
    assert rebuilt["options"] == validate_manifest(original, source)["options"]


def test_v2_matches_identical_bytes_with_different_extensions_in_both_orders(tmp_path):
    import zipfile

    from PIL import Image

    from batchconv.handoff import batch, converter_item, describe_source
    from colab.encoder_worker import run_batch

    first, second = tmp_path / "one.jpg", tmp_path / "two.jpeg"
    Image.new("RGB", (17, 19), "blue").save(first)
    second.write_bytes(first.read_bytes())
    items = []
    for path in (first, second):
        with path.open("rb") as stream:
            items.append(converter_item(describe_source(path.name, stream), "image_to_png"))
    manifest = batch(items, "ru")
    for order in ([first, second], [second, first], [first]):
        report = run_batch(manifest, order, tmp_path / "results")
        rows = report["items"]
        assert rows[0]["status"] == "completed"
        if len(order) == 1:
            assert rows[1]["error"] == "source_checksum_mismatch"
        else:
            assert rows[1]["status"] == "completed"
            assert rows[0]["output_path"] != rows[1]["output_path"]
            with zipfile.ZipFile(report["zip"]) as archive:
                assert archive.testzip() is None and len(set(archive.namelist())) == 2
            for item in rows:
                with Image.open(item["output_path"]) as image:
                    image.load()
                    assert image.format == "PNG" and image.size == (17, 19)


def test_v2_rejects_non_integer_numbers_before_selecting_sources():
    from copy import deepcopy

    from batchconv.handoff import batch, encoder_item
    from colab.encoder_worker import check_schema

    source = {"name": "clip.mp4", "size_bytes": 17, "sha256": "f" * 64}
    item = encoder_item(source, "encoder_compress_target", {"fps": 30, "target_size_bytes": 2000000})
    manifest = batch([item], "en")
    check_schema(manifest, 2)
    for group, field in (
        ("source", "size_bytes"),
        ("options", "fps"),
        ("options", "target_size_bytes"),
        ("options", "audio_bitrate"),
    ):
        malformed = deepcopy(manifest)
        values = malformed["items"][0][group]
        values[field] = float(values[field])
        with pytest.raises(WorkerError):
            check_schema(malformed, 2)


def test_v1_all_modes_roundtrip_provider_and_worker(tmp_path):
    from batchconv.compute import ColabNotebookProvider
    from batchconv.encoder import build_colab_manifest

    source = tmp_path / "ролик [4] 🎬.mp4"
    source.write_bytes(b"synthetic clip metadata")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    for mode in (
        "encoder_compatibility",
        "encoder_compress_quality",
        "encoder_compress_target",
        "encoder_lossless",
        "encoder_remux",
    ):
        options = {"target_size_bytes": 1000000} if mode == "encoder_compress_target" else {}
        doc = build_colab_manifest(source.name, source.stat().st_size, mode, options, digest)
        assert ColabNotebookProvider().build_handoff(doc) == doc
        parsed = validate_manifest(doc, source)
        assert parsed["options"] == doc["options"]
        assert parsed["job_type"] == mode

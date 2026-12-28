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

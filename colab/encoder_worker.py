"""BatchConv Colab notebook worker.

Interactive notebook-only worker. It accepts a closed JSON manifest and a local
uploaded file; it never exposes an HTTP server, tunnel, proxy, or remote worker.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mpg", ".mpeg", ".ts", ".m2ts"}
JOB_TYPES = {
    "encoder_compatibility",
    "encoder_compress_quality",
    "encoder_compress_target",
    "encoder_lossless",
    "encoder_remux",
}
RESOLUTIONS = {"source", "2160p", "1440p", "1080p", "720p", "480p", "360p"}
QUALITY = {"maximum": 18, "high": 20, "balanced": 23, "smaller": 27}
SPEED = {"fastest": "veryfast", "balanced": "medium", "smaller_file": "slow"}
AUDIO_BITRATES = {96000, 128000, 160000, 192000, 256000}
MAX_INPUT_BYTES = 500 * 1024 * 1024
MAX_OUTPUT_BYTES = 1024 * 1024 * 1024
PROCESS_TIMEOUT_SECONDS = 4 * 60 * 60


class WorkerError(RuntimeError):
    pass


def _safe_name(value: str) -> str:
    name = str(value or "")
    # Preserve the real filename (including Unicode and punctuation) so manual
    # uploads match the manifest; reject path components rather than rewriting.
    if (
        not name
        or len(name) > 180
        or Path(name).name != name
        or "/" in name
        or "\\" in name
        or any(ord(char) < 32 for char in name)
        or name in {".", ".."}
    ):
        raise WorkerError("Invalid source filename in manifest.")
    return name


def validate_manifest(manifest: dict[str, Any], source_path: Path) -> dict[str, Any]:
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise WorkerError("Unsupported BatchConv manifest schema.")
    if set(manifest) - {
        "schema_version",
        "created_by",
        "provider",
        "source",
        "job",
        "options",
        "plan",
        "notebook_url",
    }:
        raise WorkerError("Manifest contains unexpected fields.")
    if manifest.get("provider") != "colab_notebook_manual_handoff":
        raise WorkerError("Unsupported compute provider in manifest.")
    source = manifest.get("source") or {}
    job = manifest.get("job") or {}
    options = manifest.get("options") or {}
    if not isinstance(source, dict) or not isinstance(job, dict) or not isinstance(options, dict):
        raise WorkerError("Manifest source/job/options must be JSON objects.")
    if set(source) - {"name", "size_bytes", "sha256"} or set(job) - {"type", "output_extension"}:
        raise WorkerError("Manifest contains unexpected source/job fields.")
    name = _safe_name(source.get("name", ""))
    if source_path.name != name:
        raise WorkerError("The uploaded video filename does not match the manifest.")
    if source_path.suffix.lower() not in VIDEO_EXTENSIONS or not source_path.is_file():
        raise WorkerError("The uploaded file is not a supported video container.")
    size = source_path.stat().st_size
    if size <= 0 or size > MAX_INPUT_BYTES:
        raise WorkerError("The uploaded video is empty or exceeds the 500 MiB BatchConv handoff limit.")
    expected_size = source.get("size_bytes")
    if (
        isinstance(expected_size, bool)
        or not isinstance(expected_size, int)
        or expected_size <= 0
        or expected_size != size
    ):
        raise WorkerError("The uploaded video size does not match the manifest.")
    expected_sha256 = source.get("sha256")
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise WorkerError("The source SHA-256 checksum is missing or invalid.")
    digest = hashlib.sha256()
    with source_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if not hmac.compare_digest(digest.hexdigest(), expected_sha256):
        raise WorkerError("The uploaded video content does not match the BatchConv manifest checksum.")
    job_type = job.get("type")
    if job_type not in JOB_TYPES:
        raise WorkerError("Unknown encoder mode in manifest.")
    expected_extension = "mkv" if job_type in {"encoder_lossless", "encoder_remux"} else "mp4"
    if job.get("output_extension") != expected_extension:
        raise WorkerError("Manifest output container does not match the selected encoder mode.")
    if options.keys() - {
        "resolution",
        "fps",
        "quality_preset",
        "speed_preset",
        "audio_bitrate",
        "target_size_bytes",
        "hdr_to_sdr",
        "preserve_metadata",
    }:
        raise WorkerError("Manifest contains unsupported encoder options.")
    options = dict(options)
    options.setdefault("resolution", "1080p" if job_type == "encoder_compatibility" else "source")
    options.setdefault("fps", "source")
    options.setdefault("quality_preset", "high")
    options.setdefault("speed_preset", "balanced")
    options.setdefault("audio_bitrate", 160000)
    options.setdefault("hdr_to_sdr", False)
    options.setdefault("preserve_metadata", True)
    if not isinstance(options["preserve_metadata"], bool):
        raise WorkerError("Metadata preservation option must be a boolean.")
    if options["resolution"] not in RESOLUTIONS:
        raise WorkerError("Invalid resolution preset.")
    if options["fps"] not in {"source", 24, 25, 30, 50, 60}:
        raise WorkerError("Invalid FPS option.")
    if options["quality_preset"] not in QUALITY or options["speed_preset"] not in SPEED:
        raise WorkerError("Invalid quality or speed preset.")
    if options["audio_bitrate"] not in AUDIO_BITRATES:
        raise WorkerError("Invalid audio bitrate.")
    if not isinstance(options["hdr_to_sdr"], bool):
        raise WorkerError("HDR policy must be a boolean.")
    if job_type == "encoder_compress_target":
        target = options.get("target_size_bytes")
        if (
            not isinstance(target, int)
            or isinstance(target, bool)
            or not 1_000_000 <= target <= MAX_OUTPUT_BYTES
        ):
            raise WorkerError("Target size must be between 1 MB and 1 GiB.")
    elif "target_size_bytes" in options:
        raise WorkerError("Target size is only valid for target-size compression.")
    check_schema(manifest, 1)
    return {"job_type": job_type, "options": options, "source_name": name, "input_bytes": size}


def check_schema(manifest, version):
    from jsonschema import Draft202012Validator

    name = "job_manifest_v2.schema.json" if version == 2 else "job_manifest.schema.json"
    schema = json.loads(Path(__file__).with_name(name).read_text())
    if not Draft202012Validator(schema).is_valid(manifest):
        raise WorkerError("invalid_manifest")


def run_item(source, output_dir, profile, registry, plan):
    import tempfile
    import uuid

    from batchconv.converters import convert_image, run_ffmpeg, verify_image_output, verify_media_output
    from batchconv.encoder import build_target_size_commands, check_pass_stats
    from batchconv.verification import verify_profile

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"BatchConv_{uuid.uuid4().hex}.{profile.output_extension}"
    cancel = threading.Event()
    pause = threading.Event()

    def noop(*args):
        pass

    with tempfile.TemporaryDirectory(dir=output_dir) as folder:
        partial = Path(folder) / "output.part"
        if profile.engine == "pillow":
            size = convert_image(source, partial, profile, 40000000, original_name=source.name)
            verify_image_output(partial, profile.pillow_format, size)
            report = {"validation": "passed"}
        else:
            exe = registry.ffmpeg_path
            commands = [None]
            if plan.get("job_type") == "encoder_compress_target":
                commands = build_target_size_commands(exe, source, partial, Path(folder) / "pass", profile)
            for count, command in enumerate(commands, 1):
                if count == 2:
                    check_pass_stats(Path(folder) / "pass", plan["options"]["pass_encoder"], cancel)
                    if shutil.disk_usage(folder).free < plan["target_size_bytes"] + 100 * 1024**2:
                        raise WorkerError("insufficient_storage")
                print(f"{count}/{len(commands)}", profile.label)
                run_ffmpeg(
                    exe,
                    source,
                    partial,
                    profile,
                    PROCESS_TIMEOUT_SECONDS,
                    cancel,
                    noop,
                    pause,
                    noop,
                    max_output_bytes=MAX_OUTPUT_BYTES,
                    command_override=command,
                )
            verify_media_output(exe, partial, PROCESS_TIMEOUT_SECONDS)
            report = verify_profile(exe, source, partial, profile, plan, noop, PROCESS_TIMEOUT_SECONDS)
        if not 0 < partial.stat().st_size <= MAX_OUTPUT_BYTES:
            raise WorkerError("output_too_large")
        partial.replace(output)
    report.update(
        output_path=str(output), input_bytes=source.stat().st_size, output_bytes=output.stat().st_size
    )
    return report


def run_encoder(manifest, source, output_dir):
    from batchconv.encoder import analyze_video, build_encoder_profile
    from batchconv.formats import FormatRegistry

    request = validate_manifest(manifest, source)
    registry = FormatRegistry()
    analysis = analyze_video(source, source.name, registry.ffmpeg_path)
    profile, plan = build_encoder_profile(registry, analysis, request["job_type"], request["options"])
    if plan["options"].get("video_encoder") == "mpeg4":
        raise WorkerError("h264_encoder_unavailable")
    return run_item(source, output_dir, profile, registry, plan)


def run_batch(manifest, sources, output_dir):
    import uuid
    import zipfile

    from batchconv.formats import FormatRegistry
    from batchconv.handoff import describe_source

    check_schema(manifest, 2)
    items = manifest["items"]
    if (
        len({x["item_id"] for x in items}) != len(items)
        or sum(x["source"]["size_bytes"] for x in items) > MAX_OUTPUT_BYTES
        or sum(s.stat().st_size for s in sources) > MAX_OUTPUT_BYTES
    ):
        raise WorkerError("invalid_manifest")
    registry = FormatRegistry()
    folder = output_dir / uuid.uuid4().hex
    folder.mkdir(parents=True)
    files = {}
    for path in sources:
        with path.open("rb") as stream:
            f = describe_source(path.name, stream)
        files[f["sha256"], f["size_bytes"]] = path
    results = []
    completed = []
    total_output = 0
    exhausted = False
    for item in items:
        entry = {"item_id": item["item_id"], "status": "failed"}
        results.append(entry)
        desc = item["source"]
        source = files.get((desc["sha256"], desc["size_bytes"]))
        mode = item["job"]["type"]
        profile = registry.get(item["job"].get("profile_id", ""))
        if not source or source.suffix.lower() != Path(desc["name"]).suffix.lower():
            entry["error"] = "source_checksum_mismatch"
        elif mode == "convert" and (
            not profile or not registry.validate_input_extension(profile, source.name)
        ):
            entry["error"] = "unsupported_profile"
        elif exhausted or shutil.disk_usage(folder).free < 100 * 1024**2:
            exhausted = True
            entry["error"] = "insufficient_storage"
        else:
            try:
                if mode == "convert":
                    report = run_item(source, folder, profile, registry, {})
                else:
                    from batchconv.encoder import build_colab_manifest

                    portable = build_colab_manifest(
                        source.name, desc["size_bytes"], mode, item["options"], desc["sha256"]
                    )
                    report = run_encoder(portable, source, folder)
                if total_output + report["output_bytes"] > MAX_OUTPUT_BYTES:
                    Path(report["output_path"]).unlink(missing_ok=True)
                    entry["error"] = "output_too_large"
                    continue
                total_output += report["output_bytes"]
                completed.append(Path(report["output_path"]))
                entry.update(status="completed", **report)
            except (ValueError, RuntimeError, OSError, subprocess.SubprocessError):
                entry["error"] = "conversion_failed"
    result = {"items": results}
    if (
        completed
        and manifest["delivery"]["zip_completed"]
        and total_output < MAX_OUTPUT_BYTES - 65536
        and shutil.disk_usage(folder).free > total_output + 100 * 1024**2
    ):
        archive = folder / "BatchConv.zip"
        try:
            with zipfile.ZipFile(archive, "x") as bundle:
                for path in completed:
                    bundle.write(path, path.name)
            result["zip"] = str(archive)
        except OSError:
            result["zip_error"] = "archive_creation_failed"
    return result

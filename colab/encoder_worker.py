"""BatchConv Colab notebook worker.

Interactive notebook-only worker. It accepts a closed JSON manifest and a local
uploaded file; it never exposes an HTTP server, tunnel, proxy, or remote worker.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

MAX_OUTPUT_BYTES = 1024 * 1024 * 1024
PROCESS_TIMEOUT_SECONDS = 4 * 60 * 60


class WorkerError(RuntimeError):
    pass


def validate_manifest(manifest: dict[str, Any], source_path: Path) -> dict[str, Any]:
    safe = check_schema(manifest, 1)
    source = safe["source"]
    name = source["name"]
    if source_path.name != name or not source_path.is_file():
        raise WorkerError("The uploaded video filename does not match the manifest.")
    size = source_path.stat().st_size
    if source["size_bytes"] != size:
        raise WorkerError("The uploaded video size does not match the manifest.")
    digest = hashlib.sha256()
    with source_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if not hmac.compare_digest(digest.hexdigest(), source["sha256"]):
        raise WorkerError("The uploaded video content does not match the BatchConv manifest checksum.")
    return {
        "job_type": safe["job"]["type"],
        "options": safe["options"],
        "source_name": name,
        "input_bytes": size,
    }


def check_schema(manifest, version):
    from jsonschema import Draft202012Validator

    from batchconv.encoder import validate_encoder_options
    from batchconv.handoff import checked_encoder_manifest

    if type(version) is not int or version not in (1, 2):
        raise WorkerError("invalid_manifest")
    if not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int:
        raise WorkerError("invalid_manifest")
    if version == 1:
        try:
            safe = checked_encoder_manifest(manifest)
        except ValueError as exc:
            raise WorkerError(str(exc)) from exc
    name = "job_manifest_v2.schema.json" if version == 2 else "job_manifest.schema.json"
    schema = json.loads(Path(__file__).with_name(name).read_text())
    if not Draft202012Validator(schema).is_valid(manifest):
        raise WorkerError("invalid_manifest")
    if version == 1:
        return safe
    # JSON Schema treats 30.0 as an integer. Keep the same exact types as the app.
    for item in manifest["items"]:
        if type(item["source"]["size_bytes"]) is not int:
            raise WorkerError("invalid_manifest")
        mode = item["job"]["type"]
        if mode != "convert":
            try:
                validate_encoder_options(mode, item["options"])
            except ValueError as exc:
                raise WorkerError("invalid_manifest") from exc
    return manifest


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
        # Keep distinct container suffixes even when two uploads have identical bytes.
        files[f["sha256"], f["size_bytes"], path.suffix.lower()] = path
    results = []
    completed = []
    total_output = 0
    exhausted = False
    for item in items:
        entry = {"item_id": item["item_id"], "status": "failed"}
        results.append(entry)
        desc = item["source"]
        source = files.get((desc["sha256"], desc["size_bytes"], Path(desc["name"]).suffix.lower()))
        mode = item["job"]["type"]
        profile = registry.get(item["job"].get("profile_id", ""))
        if source is None:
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

"""Submit browser uploads or retained Android selections to the converter."""

from __future__ import annotations

import queue
import shutil
import uuid
from pathlib import Path

from flask import Flask, g, jsonify, request

from ..formats import FormatRegistry
from ..jobs import JobManager, ManagerClosed
from ..services.jobs import JobService
from ..settings import Settings
from ..storage.errors import resource_error
from ..storage.files import path_is_inside, safe_display_name
from .inputs import with_import
from .requests import Attempts


def register(
    app: Flask,
    settings: Settings,
    registry: FormatRegistry,
    service: JobService,
    manager: JobManager,
    attempts: Attempts,
) -> None:
    @app.post("/api/jobs")
    @attempts.once
    def create_job():
        upload = request.files.get("file")
        profile_id = (request.form.get("profile_id") or "").strip()
        profile = registry.get(profile_id)
        if upload is None or not upload.filename:
            return jsonify(error="invalid_file"), 400
        if profile is None:
            return jsonify(error="invalid_profile"), 400
        original_name = safe_display_name(upload.filename)
        if not registry.validate_input_extension(profile, original_name):
            return jsonify(error="unsupported_format"), 415
        upload_id = uuid.uuid4().hex
        job_dir = settings.work_dir / upload_id
        try:
            job_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
            source_path = job_dir / "source.bin"
            ref = service.upload_conversion(original_name, profile, source_path, upload.stream)
            return jsonify(job_id=ref.job_id, status="queued", original_name=original_name), 202
        except ValueError as exc:
            shutil.rmtree(job_dir, ignore_errors=True)
            code = str(exc)
            if code == "file_too_large":
                return jsonify(error=code), 413
            if code == "insufficient_storage":
                return jsonify(error=code), 507
            if code in {
                "unsupported_format",
                "invalid_file",
                "format_extension_mismatch",
                "empty_file",
                "image_too_large",
                "animated_image_unsupported",
            }:
                return jsonify(error=code), 415 if code in {
                    "unsupported_format",
                    "invalid_file",
                    "format_extension_mismatch",
                } else 400
            return jsonify(error="invalid_file"), 400
        except ManagerClosed:
            shutil.rmtree(job_dir, ignore_errors=True)
            raise
        except queue.Full:
            shutil.rmtree(job_dir, ignore_errors=True)
            return jsonify(error="queue_full"), 409
        except Exception as exc:
            shutil.rmtree(job_dir, ignore_errors=True)
            if code := resource_error(exc):
                return jsonify(error=code), 507 if code == "insufficient_storage" else 503
            app.logger.warning("Job creation failed (%s)", type(exc).__name__)
            return jsonify(error="internal_error"), 500

    @app.post("/api/jobs/import")
    @attempts.once
    @with_import(service)
    def create_job_from_native_import(source_path: Path, original_name: str):
        payload = g.control_payload
        if not isinstance(payload, dict):
            return jsonify(error="invalid_request"), 400
        import_id = payload.get("import_id")
        profile_id = payload.get("profile_id")
        if not isinstance(profile_id, str):
            return jsonify(error="invalid_profile"), 400
        profile = registry.get(profile_id)
        if profile is None:
            return jsonify(error="invalid_profile"), 400
        if not path_is_inside(settings.import_dir, source_path) or not source_path.is_file():
            return jsonify(error="import_not_found"), 404
        if not registry.validate_input_extension(profile, original_name):
            return jsonify(error="unsupported_format"), 415
        try:
            size = source_path.stat().st_size
            if size <= 0:
                raise ValueError("empty_file")
            if size > settings.max_file_bytes:
                raise ValueError("file_too_large")
            ref = service.convert(original_name, profile, source_path, size, retain_import=True)
            if payload.get("retain") is not True:
                manager.imports.request_delete(import_id)
            return jsonify(job_id=ref.job_id, status="queued", original_name=original_name), 202
        except ValueError as exc:
            code = str(exc)
            if code == "file_too_large":
                return jsonify(error=code), 413
            if code in {"unsupported_format", "invalid_file", "format_extension_mismatch"}:
                return jsonify(error=code), 415
            return jsonify(
                error=code
                if code in {"empty_file", "image_too_large", "animated_image_unsupported"}
                else "invalid_file"
            ), 400
        except ManagerClosed:
            raise
        except queue.Full:
            # A full queue must not discard an import; the user can retry the request.
            return jsonify(error="queue_full"), 409
        except Exception as exc:
            if code := resource_error(exc):
                return jsonify(error=code), 507 if code == "insufficient_storage" else 503
            app.logger.warning("Native import enqueue failed (%s)", type(exc).__name__)
            return jsonify(error="internal_error"), 500

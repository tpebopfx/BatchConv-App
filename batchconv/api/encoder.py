"""Video analysis and submission to the local encoder."""

from __future__ import annotations

import queue
import shutil
import uuid
from pathlib import Path

from flask import Flask, g, jsonify, request

from ..encoder import (
    VIDEO_EXTENSIONS,
    EncoderError,
    resolution_choices,
)
from ..jobs import JobManager, ManagerClosed
from ..services.jobs import JobService
from ..settings import Settings
from ..storage.errors import resource_error
from ..storage.files import safe_display_name
from ..tools.converter.validation import valid_media_signature
from .inputs import video_size, with_import
from .requests import Attempts


def register(
    app: Flask, settings: Settings, service: JobService, manager: JobManager, attempts: Attempts
) -> None:
    @app.post("/api/encoder/analyze")
    def analyze_encoder_upload():
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return jsonify(error="invalid_media_file"), 400
        original_name = safe_display_name(upload.filename)
        upload_id = uuid.uuid4().hex
        folder = settings.import_dir / upload_id
        try:
            if Path(original_name).suffix.lower() not in VIDEO_EXTENSIONS:
                raise EncoderError("unsupported_video_format")
            folder.mkdir(mode=0o700, parents=True, exist_ok=False)
            source_path = folder / "source.bin"
            total = 0
            with source_path.open("xb") as output:
                while True:
                    chunk = upload.stream.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > settings.max_file_bytes:
                        raise EncoderError("file_too_large")
                    if shutil.disk_usage(settings.import_dir).free < len(chunk) + settings.min_free_bytes:
                        raise EncoderError("insufficient_storage")
                    output.write(chunk)
            if total <= 0:
                raise EncoderError("invalid_media_file")
            if not valid_media_signature(source_path, Path(original_name).suffix.lower()):
                raise EncoderError("invalid_media_file")
            provider = request.form.get("provider", "local")
            if provider not in ("local", "colab_notebook"):
                raise EncoderError("invalid_provider")
            try:
                analysis = service.analyze(source_path, original_name) if provider == "local" else None
            except EncoderError as probe_error:
                if probe_error.code != "analysis_unavailable" or provider != "local":
                    raise
                analysis = None
            manager.imports.acquire(upload_id, "upload", original_name)
            manager.imports.release(upload_id, "upload")
            return jsonify(
                input_id=upload_id,
                original_name=original_name,
                size_bytes=total,
                analysis=analysis,
                resolutions=resolution_choices(analysis),
            )
        except EncoderError as exc:
            shutil.rmtree(folder, ignore_errors=True)
            status = (
                413 if exc.code == "file_too_large" else 507 if exc.code == "insufficient_storage" else 415
            )
            return jsonify(error=exc.code, detail=exc.detail), status
        except Exception as exc:
            shutil.rmtree(folder, ignore_errors=True)
            if code := resource_error(exc):
                return jsonify(error=code), 507 if code == "insufficient_storage" else 503
            app.logger.info("Encoder analysis upload failed (%s)", type(exc).__name__)
            return jsonify(error="analysis_failed"), 400

    @app.post("/api/encoder/analyze/import")
    @with_import(service)
    def analyze_native_encoder_import(source: Path, original_name: str):
        payload = g.control_payload
        if not isinstance(payload, dict) or not isinstance(payload.get("original_name"), str):
            return jsonify(error="invalid_request"), 400
        try:
            provider = payload.get("provider", "local")
            if provider not in ("local", "colab_notebook"):
                raise EncoderError("invalid_provider")
            size = video_size(settings, source, original_name)
            analysis = service.analyze(source, original_name) if provider == "local" else None
            return jsonify(
                input_id=payload["import_id"],
                original_name=original_name,
                size_bytes=size,
                analysis=analysis,
                resolutions=resolution_choices(analysis),
            )
        except EncoderError as exc:
            return jsonify(
                error=exc.code, detail=exc.detail
            ), 404 if exc.code == "import_not_found" else 413 if exc.code == "file_too_large" else 415

    @app.post("/api/encoder/jobs")
    @attempts.once
    @with_import(service)
    def create_encoder_job(source: Path, original_name: str):
        payload = g.control_payload
        if not isinstance(payload, dict):
            return jsonify(error="invalid_request"), 400
        try:
            job_type = payload.get("job_type")
            options = payload.get("options", {})
            if not isinstance(job_type, str) or not isinstance(options, dict):
                raise EncoderError("invalid_encoder_options")
            size = video_size(settings, source, original_name)
            submitted = service.encode(
                source, original_name, size, job_type, options, payload.get("allow_mpeg4", False)
            )
            return jsonify(
                job_id=submitted.ref.job_id,
                status="queued",
                original_name=original_name,
                profile_id=submitted.profile_id,
                output_name=submitted.output_name,
                plan=submitted.plan,
            ), 202
        except EncoderError as exc:
            status = 409 if exc.code == "queue_full" else 507 if exc.code == "insufficient_storage" else 400
            return jsonify(error=exc.code, detail=exc.detail), status
        except ManagerClosed:
            raise
        except queue.Full:
            return jsonify(error="queue_full"), 409
        except Exception as exc:
            if code := resource_error(exc):
                return jsonify(error=code), 507 if code == "insufficient_storage" else 503
            app.logger.info("Encoder job creation failed (%s)", type(exc).__name__)
            return jsonify(error="encoder_job_failed"), 500

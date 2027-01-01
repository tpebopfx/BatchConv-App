"""Stream verified results and assemble app-private archives."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from flask import Flask, g, jsonify, send_file

from ..formats import FormatRegistry
from ..jobs import JobManager
from ..services.jobs import JobService
from ..settings import Settings
from ..storage.files import path_is_inside


def register(
    app: Flask, settings: Settings, registry: FormatRegistry, service: JobService, manager: JobManager
) -> None:
    @app.get("/api/jobs/<job_id>/result")
    def job_result(job_id: str):
        with manager.results_lock:
            return stream_result(job_id)

    def stream_result(job_id):
        output = service.result(job_id)
        if not output:
            status = service.status(job_id)
            return jsonify(error="result_not_ready" if status else "job_not_found"), 409 if status else 404
        path, status = output
        profile = registry.get(status["profile_id"])
        output_mime = (
            profile.output_mime
            if profile
            else (mimetypes.guess_type(status["output_name"] or "")[0] or "application/octet-stream")
        )
        response = send_file(
            path,
            as_attachment=True,
            download_name=status["output_name"],
            mimetype=output_mime,
            conditional=True,
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post("/api/archives")
    def create_archive():
        payload = g.control_payload
        if not isinstance(payload, dict):
            return jsonify(error="invalid_request"), 400
        job_ids = payload.get("job_ids")
        if (
            not isinstance(job_ids, list)
            or not job_ids
            or len(job_ids) > settings.max_batch_files
            or any(
                not isinstance(item, str)
                or len(item) != 32
                or any(char not in "0123456789abcdef" for char in item.lower())
                for item in job_ids
            )
        ):
            return jsonify(error="invalid_job_ids"), 400
        archive_id, result = manager.create_archive(job_ids)
        if not archive_id:
            return jsonify(error=result), {"insufficient_storage": 507, "insufficient_memory": 503}.get(
                result, 409
            )
        app.extensions["batchconv_archives"][archive_id] = result
        return jsonify(archive_id=archive_id, status="completed", output_name="BatchConv_Converted.zip"), 201

    @app.get("/api/archives/<archive_id>/result")
    def archive_result(archive_id: str):
        path = app.extensions["batchconv_archives"].get(archive_id)
        if not path or not path_is_inside(settings.archive_dir, Path(path)) or not Path(path).is_file():
            return jsonify(error="archive_not_found"), 404
        response = send_file(
            path,
            as_attachment=True,
            download_name="BatchConv_Converted.zip",
            mimetype="application/zip",
            conditional=True,
        )
        response.headers["Cache-Control"] = "no-store"
        return response

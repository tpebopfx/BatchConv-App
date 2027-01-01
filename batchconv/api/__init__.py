"""Local Flask application factory and compatible public API."""

from __future__ import annotations

import hashlib
import logging
import mimetypes
import secrets
import sqlite3
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, g, jsonify, request, send_file

from ..database import HistoryDatabase
from ..encoder import (
    EncoderError,
    analyze_video,
)
from ..formats import FormatRegistry
from ..handoff import HandoffNameError, portable_name
from ..jobs import JobManager, path_is_inside, resource_error
from ..json_input import MANIFEST_BYTES, read_object
from ..services.jobs import JobService
from ..settings import Settings
from . import catalog, converter, encoder, inputs, jobs, resources, security
from .catalog import runtime_report as runtime_report
from .inputs import video_size, with_import
from .requests import Attempts
from .resources import NOTEBOOK


def create_app(
    settings: Settings,
    registry: FormatRegistry | None = None,
    database: HistoryDatabase | None = None,
    manager: JobManager | None = None,
    api_token: str | None = None,
) -> Flask:
    settings.prepare()
    app = Flask(__name__, static_folder=None)
    app.config.update(
        MAX_CONTENT_LENGTH=settings.max_file_bytes + 2 * 1024 * 1024,
        JSON_SORT_KEYS=False,
        LOCAL_ORIGIN=None,
        LOCAL_HOST=None,
        APP_TOKEN=api_token or secrets.token_urlsafe(32),
        INSTANCE_ID=secrets.token_hex(8),
    )
    registry = registry or FormatRegistry()
    database = database or HistoryDatabase(settings.database_path)
    manager = manager or JobManager(settings, registry, database)
    app.extensions["batchconv_manager"] = manager
    app.extensions["batchconv_database"] = database
    app.extensions["batchconv_registry"] = registry
    app.extensions["batchconv_archives"] = {}
    service = JobService(manager, probe=lambda *args: analyze_video(*args))
    app.extensions["batchconv_service"] = service
    app.extensions["batchconv_providers"] = service.providers
    if not any(isinstance(handler, RotatingFileHandler) for handler in app.logger.handlers):
        log_handler = RotatingFileHandler(
            settings.log_dir / "app.log", maxBytes=256 * 1024, backupCount=2, encoding="utf-8"
        )
        log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        app.logger.addHandler(log_handler)
    app.logger.setLevel(logging.INFO)

    attempts = Attempts(manager.has_job)
    security.register(app, settings)
    resources.register(app, settings)
    catalog.register(app, settings, registry)

    encoder.register(app, settings, service, manager, attempts)

    @app.post("/api/handoffs/colab")
    def prepare_batch():
        try:
            documents = request.form.getlist("request")
            if len(documents) != 1:
                raise ValueError
            data = read_object(documents[0], MANIFEST_BYTES)
            if (
                not isinstance(data, dict)
                or set(data) != {"items", "locale"}
                or not isinstance(data["items"], list)
                or not 1 <= len(data["items"]) <= settings.max_batch_files
            ):
                raise ValueError
            items = []
            for index, item in enumerate(data["items"]):
                if (
                    not isinstance(item, dict)
                    or set(item) - {"profile_id", "import_id", "name", "job_type", "options"}
                    or ("name" in item and not isinstance(item["name"], str))
                    or (item.get("import_id") is not None and not isinstance(item["import_id"], str))
                    or (
                        "job_type" in item and ("profile_id" in item or not isinstance(item["job_type"], str))
                    )
                    or (
                        "job_type" not in item
                        and ("options" in item or not isinstance(item.get("profile_id"), str))
                    )
                ):
                    raise ValueError
                if key := item.get("import_id"):
                    spec = service.imported_item(key, portable_name(item["name"]), item)
                else:
                    upload = request.files[str(index)]
                    source = service.manual.describe(upload.filename, upload.stream)
                    spec = service.handoff_item(source, item)
                items.append(spec)
            manifest = service.bundle(items, data["locale"])
            notebook = NOTEBOOK
            return jsonify(
                manifest=manifest,
                schema_version=2,
                handoff_id=manifest["handoff_id"],
                instructions="Загрузи блокнот, JSON и исходники вручную."
                if data["locale"] == "ru"
                else "Upload notebook, JSON and sources manually.",
                notebook_sha256=hashlib.sha256(notebook.read_bytes()).hexdigest(),
            )
        except HandoffNameError:
            return jsonify(error="handoff_filename"), 400
        except (KeyError, ValueError, TypeError, OSError, AttributeError):
            return jsonify(error="invalid_manifest"), 400

    @app.get("/api/handoffs/colab/notebook")
    @app.get("/api/encoder/notebook")
    def download_encoder_notebook():
        notebook_path = NOTEBOOK
        if not notebook_path.is_file():
            return jsonify(error="encoder_notebook_unavailable"), 404
        return send_file(
            notebook_path,
            mimetype="application/x-ipynb+json",
            as_attachment=True,
            download_name="BatchConv_Encoder.ipynb",
            conditional=True,
        )

    @app.post("/api/encoder/colab-manifest")
    @with_import(service)
    def create_colab_manifest(source: Path, original_name: str):
        payload = g.control_payload
        if not isinstance(payload, dict) or not isinstance(payload.get("options", {}), dict):
            return jsonify(error="invalid_request"), 400
        try:
            portable_name(payload.get("original_name"))
            size = video_size(settings, source, original_name)
            job_type = payload.get("job_type")
            if not isinstance(job_type, str):
                raise EncoderError("invalid_encoder_options")
            safe_manifest = service.single_handoff(
                source, original_name, size, job_type, payload.get("options", {})
            )
            return jsonify(
                {
                    "manifest": safe_manifest,
                    "notebook_url": safe_manifest["notebook_url"],
                    "notebook_sha256": hashlib.sha256((NOTEBOOK).read_bytes()).hexdigest(),
                    "handoff_mode": "manual_notebook_upload",
                    "notice": "The source file is not uploaded automatically. Open Colab, upload the source and this manifest in the notebook UI, then start the job.",
                }
            )
        except EncoderError as exc:
            return jsonify(error=exc.code, detail=exc.detail), 400
        except HandoffNameError:
            return jsonify(error="handoff_filename"), 400
        except (TypeError, ValueError):
            return jsonify(error="invalid_manifest"), 400

    converter.register(app, settings, registry, service, manager, attempts)
    inputs.register(app, settings, manager)

    jobs.register(app, service)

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

    @app.delete("/api/history/terminal")
    def clear_terminal_history():
        try:
            deleted = manager.clear_terminal_history()
        except (sqlite3.Error, OSError, MemoryError) as exc:
            code = resource_error(exc) or "history_cleanup_failed"
            return jsonify(error=code), {"insufficient_storage": 507, "insufficient_memory": 503}.get(
                code, 500
            )
        return jsonify(status="ok", deleted=deleted)

    @app.get("/api/history")
    def history():
        try:
            limit = min(100, max(1, int(request.args.get("limit", "50"))))
        except ValueError:
            return jsonify(error="invalid_limit"), 400
        cursor = request.args.get("before")
        before = None
        if cursor:
            parts = cursor.split("|", 1)
            if (
                len(parts) != 2
                or len(parts[1]) != 32
                or any(char not in "0123456789abcdef" for char in parts[1].lower())
            ):
                return jsonify(error="invalid_cursor"), 400
            before = (parts[0], parts[1])
        rows = database.list_jobs(limit=limit, before=before)
        items = []
        for row in rows:
            current = service.status(row["job_id"])
            available = bool(current and current["status"] == "completed")
            current = current or row
            items.append(
                {
                    "job_id": row["job_id"],
                    "original_name": row["original_name"],
                    "output_name": row.get("output_name"),
                    "profile_id": row["profile_id"],
                    "status": current.get("status", row["status"]),
                    "created_at": row["created_at"],
                    "output_bytes": row.get("output_bytes", 0),
                    "result_available": available,
                    "error_code": current.get("error_code"),
                    "job_type": row.get("job_type", "convert"),
                    "provider": row.get("provider", "local"),
                    "result_metadata": current.get("result_metadata") or {},
                }
            )
        next_cursor = f"{rows[-1]['created_at']}|{rows[-1]['job_id']}" if len(rows) == limit else None
        return jsonify(items=items, next_cursor=next_cursor)

    return app

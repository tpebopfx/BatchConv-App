"""Prepare manual Colab handoffs and serve the bundled notebook."""

from __future__ import annotations

import hashlib
from pathlib import Path

from flask import Flask, g, jsonify, request, send_file

from ..encoder import EncoderError
from ..handoff import HandoffNameError, portable_name
from ..json_input import MANIFEST_BYTES, read_object
from ..services.jobs import JobService
from ..settings import Settings
from .inputs import video_size, with_import
from .resources import NOTEBOOK


def _notebook_digest() -> str:
    return hashlib.sha256(NOTEBOOK.read_bytes()).hexdigest()


def _batch_item(service: JobService, index: int, item):
    if (
        not isinstance(item, dict)
        or set(item) - {"profile_id", "import_id", "name", "job_type", "options"}
        or ("name" in item and not isinstance(item["name"], str))
        or (item.get("import_id") is not None and not isinstance(item["import_id"], str))
        or ("job_type" in item and ("profile_id" in item or not isinstance(item["job_type"], str)))
        or ("job_type" not in item and ("options" in item or not isinstance(item.get("profile_id"), str)))
    ):
        raise ValueError
    if key := item.get("import_id"):
        return service.imported_item(key, portable_name(item["name"]), item)
    else:
        upload = request.files[str(index)]
        source = service.manual.describe(upload.filename, upload.stream)
        return service.handoff_item(source, item)


def register(app: Flask, settings: Settings, service: JobService) -> None:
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
                items.append(_batch_item(service, index, item))
            manifest = service.bundle(items, data["locale"])
            return jsonify(
                manifest=manifest,
                schema_version=2,
                handoff_id=manifest["handoff_id"],
                instructions="Загрузи блокнот, JSON и исходники вручную."
                if data["locale"] == "ru"
                else "Upload notebook, JSON and sources manually.",
                notebook_sha256=_notebook_digest(),
            )
        except HandoffNameError:
            return jsonify(error="handoff_filename"), 400
        except (KeyError, ValueError, TypeError, OSError, AttributeError):
            return jsonify(error="invalid_manifest"), 400

    @app.get("/api/handoffs/colab/notebook")
    @app.get("/api/encoder/notebook")
    def download_encoder_notebook():
        if not NOTEBOOK.is_file():
            return jsonify(error="encoder_notebook_unavailable"), 404
        return send_file(
            NOTEBOOK,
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
                    "notebook_sha256": _notebook_digest(),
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

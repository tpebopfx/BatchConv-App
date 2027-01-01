"""Import leases and validation for native selections."""

from __future__ import annotations

from functools import wraps
from pathlib import Path

from flask import Flask, g, jsonify

from ..core.errors import ContractError
from ..encoder import (
    VIDEO_EXTENSIONS,
    EncoderError,
)
from ..jobs import JobManager
from ..services.jobs import JobService
from ..settings import Settings
from ..storage.files import path_is_inside, safe_display_name
from ..tools.converter.validation import valid_media_signature


def with_import(service: JobService):
    """Hold the private file until the handler has released or transferred ownership."""

    def decorate(fn):
        @wraps(fn)
        def leased():
            data = g.control_payload
            if not isinstance(data, dict):
                return jsonify(error="invalid_request"), 400
            key = data.get("input_id") or data.get("import_id")
            name = safe_display_name(str(data.get("original_name") or "uploaded_file"))
            try:
                with service.lease(key, name) as path:
                    return fn(path, name)
            except ContractError as exc:
                return jsonify(error=exc.code), 404 if exc.code == "import_not_found" else 400

        return leased

    return decorate


def video_size(settings: Settings, source_path: Path, original_name: str) -> int:
    """Validate the actual leased source before analysis, encoding or handoff."""
    extension = Path(original_name).suffix.lower()
    if extension not in VIDEO_EXTENSIONS:
        raise EncoderError("unsupported_video_format")
    if not path_is_inside(settings.import_dir, source_path) or not source_path.is_file():
        raise EncoderError("import_not_found")
    size = source_path.stat().st_size
    if size <= 0:
        raise EncoderError("invalid_media_file")
    if size > settings.max_file_bytes:
        raise EncoderError("file_too_large")
    if not valid_media_signature(source_path, extension):
        raise EncoderError("invalid_media_file")
    return size


def register(app: Flask, settings: Settings, manager: JobManager) -> None:
    @app.delete("/api/imports/<import_id>")
    def delete_native_import(import_id: str):
        if len(import_id) != 32 or any(char not in "0123456789abcdef" for char in import_id.lower()):
            return jsonify(error="invalid_import_id"), 400
        folder = settings.import_dir / import_id
        if not path_is_inside(settings.import_dir, folder):
            return jsonify(error="invalid_import_id"), 400
        try:
            return jsonify(status=manager.imports.request_delete(import_id))
        except ValueError:
            return jsonify(error="invalid_import_id"), 400

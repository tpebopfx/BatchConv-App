from __future__ import annotations

import hashlib
import hmac
import logging
import mimetypes
import queue
import secrets
import shutil
import uuid
import warnings
from functools import wraps
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, g, jsonify, make_response, request, send_file, send_from_directory
from PIL import Image, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

from . import __version__
from .compute.colab_handoff import ColabNotebookProvider
from .compute.local import LocalComputeProvider
from .database import HistoryDatabase
from .encoder import (
    EncoderError,
    analyze_video,
    build_colab_manifest,
    build_encoder_profile,
    encoder_capabilities,
    resolution_choices,
)
from .formats import FormatRegistry
from .handoff import PROFILES, batch, converter_item, describe_source, encoder_item
from .jobs import JobManager, path_is_inside, resource_error, safe_display_name
from .json_input import MANIFEST_BYTES, read_object
from .requests import Attempts, control_payload
from .settings import Settings

IMAGE_EXT_FORMATS = {
    ".png": {"PNG"},
    ".jpg": {"JPEG"},
    ".jpeg": {"JPEG"},
    ".bmp": {"BMP"},
    ".webp": {"WEBP"},
}


def _valid_media_signature(path: Path, extension: str) -> bool:
    try:
        with path.open("rb") as stream:
            head = stream.read(4096)
    except OSError:
        return False
    if not head:
        return False
    if extension in {".mp4", ".mov", ".m4v", ".m4a", ".3gp"}:
        return len(head) >= 12 and b"ftyp" in head[4:64]
    if extension in {".mkv", ".webm"}:
        return head.startswith(bytes.fromhex("1A45DFA3"))
    if extension == ".avi":
        return head.startswith(b"RIFF") and b"AVI " in head[:16]
    if extension == ".wav":
        return head.startswith(b"RIFF") and b"WAVE" in head[:16]
    if extension == ".flac":
        return head.startswith(b"fLaC")
    if extension in {".ogg", ".opus"}:
        return head.startswith(b"OggS")
    if extension == ".mp3":
        return head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    if extension == ".aac":
        return len(head) > 1 and head[0] == 0xFF and (head[1] & 0xF6) == 0xF0
    if extension == ".ts":
        return len(head) > 376 and head[0] == 0x47 and head[188] == 0x47
    if extension in {".mpg", ".mpeg"}:
        return head.startswith(b"\x00\x00\x01")
    if extension == ".m2ts":
        return len(head) > 384 and head[4] == 0x47 and head[196] == 0x47
    if extension == ".wma":
        return head.startswith(bytes.fromhex("3026B2758E66CF11A6D900AA0062CE6C"))
    if extension == ".ape":
        return head.startswith(b"MAC ")
    if extension == ".ac3":
        return len(head) > 2 and head[:2] == b"\x0b\x77"
    return False


def _validate_upload(path: Path, original_name: str, profile, max_pixels: int) -> tuple[bool, str | None]:
    extension = Path(original_name).suffix.lower()
    if extension not in profile.accepted_input_extensions:
        return False, "unsupported_format"
    if profile.family == "image":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path, formats=tuple(IMAGE_EXT_FORMATS[extension])) as image:
                    if image.format not in IMAGE_EXT_FORMATS.get(extension, set()):
                        return False, "format_extension_mismatch"
                    if image.width * image.height > max_pixels:
                        return False, "image_too_large"
                    if getattr(image, "is_animated", False):
                        return False, "animated_image_unsupported"
                    image.verify()
        except (MemoryError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            return False, "image_too_large"
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            return False, "invalid_file"
        return True, None
    if not _valid_media_signature(path, extension):
        return False, "invalid_file"
    return True, None


def runtime_report(registry):
    """Return only non-sensitive build information to the authenticated UI."""
    import platform
    import sqlite3
    from importlib.metadata import PackageNotFoundError, version

    import PIL
    from PIL import features

    from .formats import engine_path

    try:
        flask_version = version("flask")
    except PackageNotFoundError:
        flask_version = "unknown"
    return {
        "BatchConv": __version__,
        "Python": platform.python_version(),
        "ABI": platform.machine(),
        "SQLite": sqlite3.sqlite_version,
        "Flask": flask_version,
        "Pillow": PIL.__version__,
        "Pillow modules": {fmt: features.check(fmt) for fmt in ("jpg", "zlib", "webp")},
        "FFmpeg": bool(registry.ffmpeg_path),
        "FFprobe": bool(engine_path("ffprobe")),
        "encoders": sorted(
            registry.encoders.intersection(
                {"libx264", "aac", "flac", "ffv1", "libmp3lame", "libopus", "libvpx-vp9", "mpeg4"}
            )
        ),
        "profiles": [p.profile_id for p in registry.all()],
    }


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
    app.extensions["batchconv_providers"] = {
        "local": LocalComputeProvider(bool(registry.ffmpeg_path)),
        "colab_notebook": ColabNotebookProvider(),
    }
    if not any(isinstance(handler, RotatingFileHandler) for handler in app.logger.handlers):
        log_handler = RotatingFileHandler(
            settings.log_dir / "app.log", maxBytes=256 * 1024, backupCount=2, encoding="utf-8"
        )
        log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        app.logger.addHandler(log_handler)
    app.logger.setLevel(logging.INFO)

    def boundary_error() -> tuple[bool, str | None]:
        host = (request.host or "").lower()
        host_name = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
        if host_name not in {"127.0.0.1", "localhost", "[::1]", "::1"}:
            return False, "invalid_host"
        origin = request.headers.get("Origin")
        expected_origin = app.config.get("LOCAL_ORIGIN")
        if origin and origin != (expected_origin or request.host_url.rstrip("/")):
            return False, "invalid_origin"
        expected_host = app.config.get("LOCAL_HOST")
        if expected_host and not hmac.compare_digest(host, expected_host):
            return False, "invalid_host"
        return True, None

    def require_token() -> tuple[bool, str | None]:
        ok, error = boundary_error()
        if not ok:
            return False, error
        supplied = request.headers.get("X-App-Token", "")
        if not supplied or not hmac.compare_digest(supplied.encode(), app.config["APP_TOKEN"].encode()):
            return False, "unauthorized"
        return True, None

    attempts = Attempts()

    @app.before_request
    def authorize_private_requests():
        if request.path == "/api/handoffs/colab":
            request.max_content_length = settings.max_pending_bytes + 2 * 1024 * 1024
        if request.path.startswith("/api/") and request.path not in {"/api/health", "/api/dev-config"}:
            ok, error = require_token()
            if not ok:
                return jsonify(error=error), 401 if error == "unauthorized" else 403
        if request.method == "POST":
            try:
                g.control_payload = control_payload()
            except ValueError:
                return jsonify(error="invalid_request"), 400
        return None

    def with_import(fn):
        @wraps(fn)
        def leased():
            data = g.control_payload
            if not isinstance(data, dict):
                return jsonify(error="invalid_request"), 400
            key = data.get("input_id") or data.get("import_id")
            holder = "request:" + uuid.uuid4().hex
            try:
                manager.imports.acquire(
                    key, holder, safe_display_name(str(data.get("original_name") or "uploaded_file"))
                )
            except ValueError as exc:
                return jsonify(error=str(exc)), 404 if str(exc) == "import_not_found" else 400
            try:
                return fn()
            finally:
                manager.imports.release(key, holder)

        return leased

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
            "frame-src 'none'; frame-ancestors 'none'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(MemoryError)
    def out_of_memory(_error):
        return jsonify(error="insufficient_memory"), 503

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return jsonify(error="file_too_large", message="The selected file exceeds the configured limit."), 413

    @app.get("/")
    def index():
        response = make_response(
            send_from_directory(Path(__file__).resolve().parent.parent / "ui", "index.html")
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/assets/<path:filename>")
    def assets(filename: str):
        return send_from_directory(Path(__file__).resolve().parent.parent / "ui", filename)

    @app.get("/license-text/<filename>")
    def license_text(filename: str):
        if not filename.lower().endswith(".txt") or "\\" in filename:
            return "", 404
        return send_from_directory(
            Path(__file__).resolve().parent.parent / "LICENSES" / "upstream", filename, mimetype="text/plain"
        )

    @app.get("/api/dev-config")
    def dev_config():
        if not settings.allow_dev_token_endpoint:
            return jsonify(error="not_available"), 404
        ok, error = boundary_error()
        if not ok:
            return jsonify(error=error), 403
        return jsonify(token=app.config["APP_TOKEN"])

    @app.get("/api/health")
    def health():
        return jsonify(status="ok", app_version=__version__, instance=app.config["INSTANCE_ID"])

    @app.get("/api/formats")
    def formats():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        return jsonify(
            **registry.public_payload(max_input_bytes=settings.max_file_bytes),
            max_batch_files=settings.max_batch_files,
            max_file_bytes=settings.max_file_bytes,
            portable=PROFILES,
            app_version=__version__,
            runtime=runtime_report(registry),
        )

    @app.get("/api/encoder/capabilities")
    def get_encoder_capabilities():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        payload = encoder_capabilities(registry)
        providers = app.extensions["batchconv_providers"]
        payload["compute_providers"] = {
            key: {
                "available": provider.capabilities().available,
                "mode": provider.capabilities().mode,
                "reason": provider.capabilities().reason,
            }
            for key, provider in providers.items()
        }
        payload["max_input_bytes"] = settings.max_file_bytes
        payload["target_size_max_bytes"] = min(settings.max_output_bytes, 1024 * 1024 * 1024)
        return jsonify(payload)

    def _encoder_input(import_id: str, display_name: str, *, analyze: bool = True):
        if (
            not isinstance(import_id, str)
            or len(import_id) != 32
            or any(char not in "0123456789abcdef" for char in import_id.lower())
        ):
            raise EncoderError("invalid_import_id")
        original_name = safe_display_name(display_name)
        extension = Path(original_name).suffix.lower()
        from .encoder import VIDEO_EXTENSIONS

        if extension not in VIDEO_EXTENSIONS:
            raise EncoderError("unsupported_video_format")
        folder = settings.import_dir / import_id
        source_path = folder / "source.bin"
        if not path_is_inside(settings.import_dir, source_path) or not source_path.is_file():
            raise EncoderError("import_not_found")
        size = source_path.stat().st_size
        if size <= 0:
            raise EncoderError("invalid_media_file")
        if size > settings.max_file_bytes:
            raise EncoderError("file_too_large")
        if not _valid_media_signature(source_path, extension):
            raise EncoderError("invalid_media_file")
        analysis = analyze_video(source_path, original_name, registry.ffmpeg_path) if analyze else None
        return source_path, original_name, size, analysis

    @app.post("/api/encoder/analyze")
    def analyze_encoder_upload():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return jsonify(error="invalid_media_file"), 400
        original_name = safe_display_name(upload.filename)
        upload_id = uuid.uuid4().hex
        folder = settings.import_dir / upload_id
        try:
            from .encoder import VIDEO_EXTENSIONS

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
            if not _valid_media_signature(source_path, Path(original_name).suffix.lower()):
                raise EncoderError("invalid_media_file")
            provider = request.form.get("provider", "local")
            if provider not in ("local", "colab_notebook"):
                raise EncoderError("invalid_provider")
            try:
                analysis = (
                    analyze_video(source_path, original_name, registry.ffmpeg_path)
                    if provider == "local"
                    else None
                )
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
    @with_import
    def analyze_native_encoder_import():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        payload = g.control_payload
        if not isinstance(payload, dict) or not isinstance(payload.get("original_name"), str):
            return jsonify(error="invalid_request"), 400
        try:
            provider = payload.get("provider", "local")
            if provider not in ("local", "colab_notebook"):
                raise EncoderError("invalid_provider")
            source, original_name, size, analysis = _encoder_input(
                payload.get("import_id"), payload["original_name"], analyze=(provider == "local")
            )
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
    @with_import
    def create_encoder_job():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        payload = g.control_payload
        if not isinstance(payload, dict):
            return jsonify(error="invalid_request"), 400
        try:
            job_type = payload.get("job_type")
            options = payload.get("options", {})
            if not isinstance(job_type, str) or not isinstance(options, dict):
                raise EncoderError("invalid_encoder_options")
            source, original_name, size, analysis = _encoder_input(
                payload.get("input_id"), str(payload.get("original_name") or "")
            )
            profile, plan = build_encoder_profile(registry, analysis, job_type, options)
            if plan["options"].get("video_encoder") == "mpeg4" and payload.get("allow_mpeg4") is not True:
                raise EncoderError("h264_encoder_unavailable")
            if profile.output_extension not in {"mp4", "mkv"}:
                raise EncoderError("invalid_output_profile")
            if shutil.disk_usage(settings.import_dir).free < settings.min_free_bytes * 2:
                raise EncoderError("insufficient_storage")
            queued = manager.enqueue(
                original_name, profile, source, size, job_type=job_type, provider="local", job_metadata=plan
            )
            return jsonify(
                job_id=queued["job_id"],
                status="queued",
                original_name=original_name,
                profile_id=profile.profile_id,
                output_name=queued["output_name"],
                plan={key: value for key, value in plan.items() if key not in {"source_analysis"}},
            ), 202
        except EncoderError as exc:
            status = 409 if exc.code == "queue_full" else 507 if exc.code == "insufficient_storage" else 400
            return jsonify(error=exc.code, detail=exc.detail), status
        except queue.Full:
            return jsonify(error="queue_full"), 409
        except Exception as exc:
            if code := resource_error(exc):
                return jsonify(error=code), 507 if code == "insufficient_storage" else 503
            app.logger.info("Encoder job creation failed (%s)", type(exc).__name__)
            return jsonify(error="encoder_job_failed"), 500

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
                    holder = "handoff:" + uuid.uuid4().hex
                    path = manager.imports.acquire(key, holder, safe_display_name(item["name"]))
                    try:
                        with path.open("rb") as stream:
                            source = describe_source(item["name"], stream)
                    finally:
                        manager.imports.release(key, holder)
                else:
                    upload = request.files[str(index)]
                    source = describe_source(upload.filename, upload.stream)
                if "job_type" in item:
                    items.append(encoder_item(source, item["job_type"], item.get("options", {})))
                else:
                    items.append(converter_item(source, item["profile_id"]))
            manifest = batch(items, data["locale"])
            notebook = Path(__file__).resolve().parent.parent / "colab" / "BatchConv_Encoder.ipynb"
            return jsonify(
                manifest=manifest,
                schema_version=2,
                handoff_id=manifest["handoff_id"],
                instructions="Загрузи блокнот, JSON и исходники вручную."
                if data["locale"] == "ru"
                else "Upload notebook, JSON and sources manually.",
                notebook_sha256=hashlib.sha256(notebook.read_bytes()).hexdigest(),
            )
        except (KeyError, ValueError, TypeError, OSError, AttributeError):
            return jsonify(error="invalid_manifest"), 400

    @app.get("/api/handoffs/colab/notebook")
    @app.get("/api/encoder/notebook")
    def download_encoder_notebook():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        notebook_path = Path(__file__).resolve().parent.parent / "colab" / "BatchConv_Encoder.ipynb"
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
    @with_import
    def create_colab_manifest():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        payload = g.control_payload
        if not isinstance(payload, dict) or not isinstance(payload.get("options", {}), dict):
            return jsonify(error="invalid_request"), 400
        try:
            source, original_name, size, _analysis = _encoder_input(
                payload.get("input_id"), str(payload.get("original_name") or ""), analyze=False
            )
            job_type = payload.get("job_type")
            if not isinstance(job_type, str):
                raise EncoderError("invalid_encoder_options")
            digest = hashlib.sha256()
            with source.open("rb") as input_stream:
                for chunk in iter(lambda: input_stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            manifest = build_colab_manifest(
                original_name, size, job_type, payload.get("options", {}), digest.hexdigest()
            )
            safe_manifest = app.extensions["batchconv_providers"]["colab_notebook"].build_handoff(manifest)
            return jsonify(
                {
                    "manifest": safe_manifest,
                    "notebook_url": safe_manifest["notebook_url"],
                    "notebook_sha256": hashlib.sha256(
                        (
                            Path(__file__).resolve().parent.parent / "colab" / "BatchConv_Encoder.ipynb"
                        ).read_bytes()
                    ).hexdigest(),
                    "handoff_mode": "manual_notebook_upload",
                    "notice": "The source file is not uploaded automatically. Open Colab, upload the source and this manifest in the notebook UI, then start the job.",
                }
            )
        except EncoderError as exc:
            return jsonify(error=exc.code, detail=exc.detail), 400
        except (TypeError, ValueError):
            return jsonify(error="invalid_manifest"), 400

    @app.post("/api/jobs")
    @attempts.once
    def create_job():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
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
            total = 0
            with source_path.open("xb") as target:
                while True:
                    chunk = upload.stream.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > settings.max_file_bytes:
                        raise ValueError("file_too_large")
                    if shutil.disk_usage(settings.work_dir).free < len(chunk) + settings.min_free_bytes:
                        raise ValueError("insufficient_storage")
                    target.write(chunk)
            if total == 0:
                raise ValueError("empty_file")
            valid, validation_error = _validate_upload(
                source_path, original_name, profile, settings.max_image_pixels
            )
            if not valid:
                raise ValueError(validation_error or "invalid_file")
            queued = manager.enqueue(original_name, profile, source_path, total)
            return jsonify(job_id=queued["job_id"], status="queued", original_name=original_name), 202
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
    @with_import
    def create_job_from_native_import():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        payload = g.control_payload
        if not isinstance(payload, dict):
            return jsonify(error="invalid_request"), 400
        import_id = payload.get("import_id")
        profile_id = payload.get("profile_id")
        if (
            not isinstance(import_id, str)
            or len(import_id) != 32
            or any(char not in "0123456789abcdef" for char in import_id.lower())
        ):
            return jsonify(error="invalid_import_id"), 400
        if not isinstance(profile_id, str):
            return jsonify(error="invalid_profile"), 400
        profile = registry.get(profile_id)
        if profile is None:
            return jsonify(error="invalid_profile"), 400
        import_folder = settings.import_dir / import_id
        source_path = import_folder / "source.bin"
        if not path_is_inside(settings.import_dir, source_path) or not source_path.is_file():
            return jsonify(error="import_not_found"), 404
        original_name = safe_display_name(str(payload.get("original_name") or "uploaded_file"))
        if not registry.validate_input_extension(profile, original_name):
            return jsonify(error="unsupported_format"), 415
        try:
            size = source_path.stat().st_size
            if size <= 0:
                raise ValueError("empty_file")
            if size > settings.max_file_bytes:
                raise ValueError("file_too_large")
            valid, validation_error = _validate_upload(
                source_path, original_name, profile, settings.max_image_pixels
            )
            if not valid:
                raise ValueError(validation_error or "invalid_file")
            queued = manager.enqueue(original_name, profile, source_path, size, retain_import=True)
            if payload.get("retain") is not True:
                manager.imports.request_delete(import_id)
            return jsonify(job_id=queued["job_id"], status="queued", original_name=original_name), 202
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
        except queue.Full:
            # A full queue must not discard an import; the user can retry the request.
            return jsonify(error="queue_full"), 409
        except Exception as exc:
            if code := resource_error(exc):
                return jsonify(error=code), 507 if code == "insufficient_storage" else 503
            app.logger.warning("Native import enqueue failed (%s)", type(exc).__name__)
            return jsonify(error="internal_error"), 500

    @app.delete("/api/imports/<import_id>")
    def delete_native_import(import_id: str):
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        if len(import_id) != 32 or any(char not in "0123456789abcdef" for char in import_id.lower()):
            return jsonify(error="invalid_import_id"), 400
        folder = settings.import_dir / import_id
        if not path_is_inside(settings.import_dir, folder):
            return jsonify(error="invalid_import_id"), 400
        try:
            return jsonify(status=manager.imports.request_delete(import_id))
        except ValueError:
            return jsonify(error="invalid_import_id"), 400

    @app.get("/api/jobs/<job_id>")
    def get_job(job_id: str):
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        status = manager.status(job_id)
        if not status:
            return jsonify(error="job_not_found"), 404
        return jsonify(status)

    @app.post("/api/jobs/<job_id>/control")
    def control_job(job_id: str):
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        payload = g.control_payload
        if not isinstance(payload, dict):
            return jsonify(error="invalid_request"), 400
        action = payload.get("action")
        if not isinstance(action, str) or action not in {"pause", "resume", "cancel"}:
            return jsonify(error="invalid_action"), 400
        success, code = manager.control(job_id, action)
        if not success:
            status_code = 404 if code == "job_not_found" else 409
            return jsonify(error=code), status_code
        return jsonify(status="ok", job=manager.status(job_id))

    @app.get("/api/jobs/<job_id>/result")
    def job_result(job_id: str):
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        with manager.results_lock:
            return stream_result(job_id)

    def stream_result(job_id):
        output = manager.get_output(job_id)
        if not output:
            status = manager.status(job_id)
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
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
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
            return jsonify(error=result), {"insufficient_storage": 507, "insufficient_memory": 503}.get(result, 409)
        app.extensions["batchconv_archives"][archive_id] = result
        return jsonify(archive_id=archive_id, status="completed", output_name="BatchConv_Converted.zip"), 201

    @app.get("/api/archives/<archive_id>/result")
    def archive_result(archive_id: str):
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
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
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
        deleted = manager.clear_terminal_history()
        return jsonify(status="ok", deleted=deleted)

    @app.get("/api/history")
    def history():
        ok, error = require_token()
        if not ok:
            return jsonify(error=error), 401 if error == "unauthorized" else 403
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
            current = manager.status(row["job_id"]) or row
            path = settings.data_dir / (row.get("output_relpath") or "")
            available = bool(
                current.get("status") == "completed"
                and row.get("output_relpath")
                and path_is_inside(settings.result_dir, path)
                and path.is_file()
            )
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

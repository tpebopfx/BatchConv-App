"""Authorize the API before reading form data, JSON or uploads."""

import hmac

from flask import Flask, current_app, g, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from ..jobs import ManagerClosed
from ..settings import Settings
from .requests import control_payload

PUBLIC_API = {"/api/health", "/api/dev-config"}


def boundary_error() -> tuple[bool, str | None]:
    host = (request.host or "").lower()
    host_name = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
    if host_name not in {"127.0.0.1", "localhost", "[::1]", "::1"}:
        return False, "invalid_host"
    origin = request.headers.get("Origin")
    expected_origin = current_app.config.get("LOCAL_ORIGIN")
    if origin and origin != (expected_origin or request.host_url.rstrip("/")):
        return False, "invalid_origin"
    expected_host = current_app.config.get("LOCAL_HOST")
    if expected_host and not hmac.compare_digest(host, expected_host):
        return False, "invalid_host"
    return True, None


def require_token() -> tuple[bool, str | None]:
    ok, error = boundary_error()
    if not ok:
        return False, error
    supplied = request.headers.get("X-App-Token", "")
    if not supplied or not hmac.compare_digest(supplied.encode(), current_app.config["APP_TOKEN"].encode()):
        return False, "unauthorized"
    return True, None


def register(app: Flask, settings: Settings) -> None:
    @app.errorhandler(ManagerClosed)
    def admission_closed(exc):
        return jsonify(error="app_closed"), 503

    @app.before_request
    def authorize_private_requests():
        if request.path == "/api/handoffs/colab":
            request.max_content_length = settings.max_pending_bytes + 2 * 1024 * 1024
        if request.path.startswith("/api/") and request.path not in PUBLIC_API:
            ok, error = require_token()
            if not ok:
                return jsonify(error=error), 401 if error == "unauthorized" else 403
        if request.method == "POST":
            try:
                g.control_payload = control_payload()
            except ValueError:
                return jsonify(error="invalid_request"), 400
        return None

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

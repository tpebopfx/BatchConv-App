"""Serve packaged UI and license files from the application root."""

from pathlib import Path

from flask import Flask, jsonify, make_response, send_from_directory

from .. import __version__
from ..settings import Settings
from .security import boundary_error

ROOT = Path(__file__).resolve().parents[2]
NOTEBOOK = ROOT / "colab" / "BatchConv_Encoder.ipynb"


def register(app: Flask, settings: Settings) -> None:
    @app.get("/")
    def index():
        response = make_response(send_from_directory(ROOT / "ui", "index.html"))
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/assets/<path:filename>")
    def assets(filename: str):
        return send_from_directory(ROOT / "ui", filename)

    @app.get("/license-text/<filename>")
    def license_text(filename: str):
        if not filename.lower().endswith(".txt") or "\\" in filename:
            return "", 404
        return send_from_directory(ROOT / "LICENSES" / "upstream", filename, mimetype="text/plain")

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

"""Describe local formats and provider capabilities to the authenticated UI."""

import sqlite3

from flask import Flask, jsonify

from .. import __version__
from ..encoder import encoder_capabilities
from ..formats import FormatRegistry, engine_path
from ..handoff import PROFILES
from ..settings import Settings


def runtime_report(registry):
    """Return only non-sensitive build information to the authenticated UI."""
    import platform
    from importlib.metadata import PackageNotFoundError, version

    import PIL
    from PIL import features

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


def register(app: Flask, settings: Settings, registry: FormatRegistry) -> None:
    @app.get("/api/formats")
    def formats():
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
        payload = encoder_capabilities(registry)
        providers = app.extensions["batchconv_providers"]
        payload["compute_providers"] = {}
        for key, provider in providers.items():
            caps = provider.capabilities()
            payload["compute_providers"][key] = {
                "available": caps.available,
                "mode": caps.mode,
                "reason": caps.reason,
            }
        payload["max_input_bytes"] = settings.max_file_bytes
        payload["target_size_max_bytes"] = min(settings.max_output_bytes, 1024 * 1024 * 1024)
        return jsonify(payload)

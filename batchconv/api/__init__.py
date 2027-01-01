"""Local Flask application factory and compatible public API."""

from __future__ import annotations

import logging
import secrets
from logging.handlers import RotatingFileHandler

from flask import Flask

from ..encoder import analyze_video
from ..formats import FormatRegistry
from ..jobs import JobManager
from ..services.jobs import JobService
from ..settings import Settings
from ..storage.database import HistoryDatabase
from . import catalog, converter, encoder, handoff, history, inputs, jobs, resources, results, security
from .catalog import runtime_report as runtime_report
from .requests import Attempts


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

    handoff.register(app, settings, service)
    converter.register(app, settings, registry, service, manager, attempts)
    inputs.register(app, settings, manager)

    jobs.register(app, service)
    results.register(app, settings, registry, service, manager)
    history.register(app, database, service, manager)

    return app

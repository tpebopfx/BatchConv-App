"""Rebuild local job state from SQLite without executing historical operations."""

from __future__ import annotations

import threading
from datetime import UTC, datetime
from typing import Any

from ..core.errors import ContractError
from ..core.models import identifier


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def restored_module(tools, job: dict[str, Any]) -> str:
    # Historical ownership is descriptive. Never load or run a tool from SQLite.
    try:
        return identifier(job.get("job_metadata", {}).get("module_id"))
    except ContractError:
        try:
            return tools.owner(job.get("job_type", "convert"))
        except ContractError:
            return "unknown"


def restore_jobs(database, tools) -> dict[str, dict[str, Any]]:
    jobs = {}
    for row in database.restore_jobs():
        job = dict(row)
        job["module_id"] = restored_module(tools, job)
        job.update(
            {
                "process": None,
                "cancel_event": threading.Event(),
                "pause_event": threading.Event(),
                "source_path": None,
            }
        )
        if job["status"] in {"queued", "processing", "paused", "cancelling"}:
            job["status"] = "failed"
            job["stage"] = "interrupted"
            job["error_code"] = "app_restarted"
            job["error_message"] = "The app was closed before this conversion finished."
            job["updated_at"] = utc_now()
            job["progress"] = None
            database.upsert_job(job)
        jobs[job["job_id"]] = job
    return jobs

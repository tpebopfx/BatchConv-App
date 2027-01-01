"""Present paged history and coordinate removal with the job manager."""

from __future__ import annotations

import sqlite3

from flask import Flask, jsonify, request

from ..jobs import JobManager
from ..services.jobs import JobService
from ..storage.database import HistoryDatabase
from ..storage.errors import resource_error


def _history_item(row: dict, current: dict | None) -> dict:
    """Expose only public fields. A historical row alone cannot prove availability."""
    available = bool(current and current["status"] == "completed")
    current = current or row
    return {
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


def register(app: Flask, database: HistoryDatabase, service: JobService, manager: JobManager) -> None:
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
        items = [_history_item(row, service.status(row["job_id"])) for row in rows]
        next_cursor = f"{rows[-1]['created_at']}|{rows[-1]['job_id']}" if len(rows) == limit else None
        return jsonify(items=items, next_cursor=next_cursor)

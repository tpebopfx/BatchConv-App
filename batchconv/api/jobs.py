"""Read or control an existing job, independently of its originating tool."""

from __future__ import annotations

from flask import Flask, g, jsonify

from ..services.jobs import JobService


def register(app: Flask, service: JobService) -> None:
    @app.get("/api/jobs/<job_id>")
    def get_job(job_id: str):
        status = service.status(job_id)
        if not status:
            return jsonify(error="job_not_found"), 404
        return jsonify(status)

    @app.post("/api/jobs/<job_id>/control")
    def control_job(job_id: str):
        payload = g.control_payload
        if not isinstance(payload, dict):
            return jsonify(error="invalid_request"), 400
        action = payload.get("action")
        if not isinstance(action, str) or action not in {"pause", "resume", "cancel"}:
            return jsonify(error="invalid_action"), 400
        success, code = service.control(job_id, action)
        if not success:
            status_code = 404 if code == "job_not_found" else 409
            return jsonify(error=code), status_code
        return jsonify(status="ok", job=service.status(job_id))

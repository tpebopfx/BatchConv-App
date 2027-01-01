"""Process control shared by status reporting, user actions and worker shutdown.

The manager holds its state lock and persists successful transitions.
"""

from __future__ import annotations

import os
import signal
import time


def _live_posix_process(job):
    process = job.get("process")
    return os.name == "posix" and process is not None and process.poll() is None


def can_pause(job):
    return job["status"] == "processing" and job["stage"] != "verifying" and _live_posix_process(job)


def can_resume(job):
    return job["status"] == "paused" and _live_posix_process(job)


def pause(job) -> tuple[bool, str]:
    if not can_pause(job):
        return False, "invalid_transition"
    try:
        job["process"].send_signal(signal.SIGSTOP)
    except OSError:
        return False, "process_not_running"
    job["pause_event"].set()
    job["pause_started_monotonic"] = time.monotonic()
    job["status"] = "paused"
    job["paused_stage"] = job["stage"]
    job["stage"] = "paused"
    return True, "ok"


def resume(job) -> tuple[bool, str]:
    if not can_resume(job):
        return False, "invalid_transition"
    try:
        job["process"].send_signal(signal.SIGCONT)
    except OSError:
        return False, "process_not_running"
    job["pause_event"].clear()
    started = job.get("pause_started_monotonic")
    if started is not None:
        job["total_paused_seconds"] = float(job.get("total_paused_seconds") or 0.0) + max(
            0.0, time.monotonic() - float(started)
        )
    job["pause_started_monotonic"] = None
    job["status"] = "processing"
    job["stage"] = job.pop("paused_stage", "encoding")
    return True, "ok"


def terminate(process, *, paused: bool) -> None:
    if paused and os.name == "posix":
        try:
            process.send_signal(signal.SIGCONT)
        except OSError:
            pass
    try:
        process.terminate()
    except OSError:
        pass


def attach(job, process) -> None:
    """Apply a cancellation or pause requested before the process became visible."""
    job["process"] = process
    try:
        if job["cancel_event"].is_set() and process.poll() is None:
            process.terminate()
        elif job["pause_event"].is_set() and _live_posix_process(job):
            process.send_signal(signal.SIGSTOP)
    except OSError:
        pass

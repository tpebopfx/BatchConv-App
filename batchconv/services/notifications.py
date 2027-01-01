"""Mirror active local jobs to Android independently of WebView timers and Kivy's clock."""

from __future__ import annotations

import logging
import threading

from ..core.models import JobSnapshot

logger = logging.getLogger(__name__)


def presentation(job: JobSnapshot) -> tuple:
    """No file names, paths, credentials or error details cross the native boundary."""
    # FFmpeg can reach 99.5% before verification and publication of the result.
    if job.progress is None:
        percent = -1
    elif job.progress == 1:
        percent = 100
    else:
        percent = min(99, round(job.progress * 100))
    return (
        job.ref.job_id,
        job.module_id,
        job.status,
        percent,
        job.can_pause,
        job.can_resume,
        job.can_cancel,
    )


class NotificationMonitor:
    def __init__(self, service, sink):
        self.service = service
        self.manager = service.manager
        self.sink = sink
        self.closed = threading.Event()
        self.thread = threading.Thread(target=self._run, name="batchconv-notifications", daemon=True)

    def start(self):
        self.thread.start()

    def close(self):
        self.closed.set()
        self.manager.work_available.set()
        self.thread.join(timeout=2)

    def _apply(self, action, current, jobs):
        if not {
            "pause": current.can_pause,
            "resume": current.can_resume,
            "cancel": current.can_cancel,
        }.get(action):
            return
        if action == "cancel" and current.module_id == "converter":
            # Match the queue's Cancel button, including files the WebView is
            # still preparing. Work from this snapshot, never from a later run.
            self.sink.cancelSeries(current.ref.job_id)
            for job in reversed(jobs):
                if job.module_id == "converter" and job.can_cancel:
                    self.service.control(job.ref.job_id, action)
        else:
            self.service.control(current.ref.job_id, action)

    def refresh(self) -> bool:
        jobs = self.manager.active_snapshots()
        if jobs:
            current = jobs[0]
            action = self.sink.takeAction(current.ref.job_id)
            if action:
                self._apply(action, current, jobs)
                jobs = self.manager.active_snapshots()
        if not jobs:
            self.sink.hide()
            return False
        self.sink.present(*presentation(jobs[0]))
        return True

    def _run(self):
        timeout = None
        try:
            while not self.closed.is_set():
                self.manager.work_available.wait(timeout)
                if self.closed.is_set():
                    break
                try:
                    timeout = 0.4 if self.refresh() else None
                except Exception as exc:
                    # A bridge or system failure must not interrupt the worker.
                    logger.warning("Notification update failed (%s)", type(exc).__name__)
                    timeout = 2.0
        finally:
            self.sink.hide()

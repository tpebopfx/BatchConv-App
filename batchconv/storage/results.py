"""Manage result files only. The manager owns job state and the SQLite transaction."""

from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path
from threading import Event
from typing import Any

from ..settings import Settings
from .files import file_identity

logger = logging.getLogger("batchconv.jobs")


def result_digest(path: Path, identity: tuple[int, ...], cancel: Event | None = None) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            if cancel is not None and cancel.is_set():
                raise InterruptedError("cancelled")
            digest.update(block)
    if file_identity(path) != identity:
        raise RuntimeError("result_verification_failed")
    return digest.hexdigest()


class ResultStore:
    """Stage a deletion before commit and reconcile private names with surviving rows."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def path_for(self, job: dict[str, Any]) -> Path | None:
        # Only manage our own flat result files, never arbitrary database paths.
        rel = job.get("output_relpath") or ""
        if not isinstance(rel, str) or not re.fullmatch(r"results/[a-f0-9]{32}[.][a-zA-Z0-9]{1,16}", rel):
            return None
        path = self.settings.data_dir / rel
        if path.stem != job["job_id"] or path.parent.is_symlink():
            return None
        return path

    def valid(self, job: dict[str, Any]) -> bool:
        path = self.path_for(job)
        # A broken integrity record is not a pre-digest legacy entry.
        if path is None or job.get("_invalid_job_metadata"):
            return False
        try:
            identity = file_identity(path)
            if not identity[2] or identity[2] != job.get("output_bytes"):
                return False
            metadata = job.get("job_metadata") or {}
            # Pre-integrity history only recorded the expected length.
            if "output_sha256" in metadata and job.get("_verified") != identity:
                if result_digest(path, identity) != metadata["output_sha256"]:
                    return False
                job["_verified"] = identity
            return True
        except (ValueError, OSError, RuntimeError):
            return False

    def stage_deletion(self, job: dict[str, Any]) -> None:
        path = self.path_for(job)
        if path is None:
            return
        pending = path.with_name(path.name + ".deleting")
        if os.path.lexists(pending) or path.is_symlink():
            raise OSError("result_cleanup_conflict")
        try:
            file_identity(path)
        except ValueError:
            if os.path.lexists(path):
                raise OSError("unexpected_result_type") from None
            return
        path.rename(pending)

    def recover(self, jobs: dict[str, dict[str, Any]]) -> None:
        root = self.settings.result_dir
        if root.is_symlink():
            return
        for pending in root.glob("*.deleting"):
            if not re.fullmatch(r"[a-f0-9]{32}[.][a-zA-Z0-9]{1,16}[.]deleting", pending.name):
                continue
            output = pending.with_suffix("")
            job = jobs.get(output.stem)
            try:
                if pending.is_symlink() or not pending.is_file():
                    continue
                if job is None:
                    pending.unlink()
                elif self.path_for(job) == output and not os.path.lexists(output):
                    pending.rename(output)
            except OSError:
                logger.warning("Could not recover a pending result deletion")

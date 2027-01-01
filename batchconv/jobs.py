from __future__ import annotations

import errno
import hashlib
import logging
import os
import queue
import re
import shutil
import signal
import sqlite3
import subprocess
import threading
import time
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .compute.preparation import file_identity
from .converters import convert_image, run_ffmpeg, verify_image_output, verify_media_output
from .core.errors import ContractError
from .core.models import JobSnapshot
from .database import HistoryDatabase
from .encoder import build_target_size_commands, check_pass_stats
from .formats import FormatProfile, FormatRegistry
from .imports import Imports
from .settings import Settings
from .tools.registry import builtins
from .verification import verify_profile


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def resource_error(exc: Exception) -> str | None:
    """Map only confirmed resource failures. Never expose paths or raw driver errors."""
    if isinstance(exc, MemoryError) or isinstance(exc, OSError) and exc.errno == errno.ENOMEM:
        return "insufficient_memory"
    if isinstance(exc, OSError) and exc.errno in (errno.ENOSPC, errno.EDQUOT):
        return "insufficient_storage"
    if isinstance(exc, sqlite3.Error) and getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL:
        return "insufficient_storage"
    return None


def safe_display_name(name: str) -> str:
    # Keep Unicode for display but remove both path separators and control characters.
    name = (name or "uploaded_file").replace("\\", "/").split("/")[-1]
    name = "".join(ch for ch in name if ch.isprintable() and ch not in "\x00\r\n")
    # Keep the exact display label when it fits. It is never a storage path.
    if name not in {"", ".", ".."} and len(name) <= 196 and len(name.encode()) <= 255:
        return name
    suffix = Path(name).suffix[:16]
    stem = Path(name).stem.encode()[:180].decode(errors="ignore").strip(". ")
    return (stem or "uploaded_file") + suffix


def path_is_inside(root: Path, candidate: Path) -> bool:
    root_resolved = root.resolve()
    candidate_resolved = candidate.resolve()
    return candidate_resolved == root_resolved or root_resolved in candidate_resolved.parents


def _digest(path, identity, cancel=None):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            if cancel is not None and cancel.is_set():
                raise InterruptedError("cancelled")
            digest.update(block)
    if file_identity(path) != identity:
        raise RuntimeError("result_verification_failed")
    return digest.hexdigest()


class ManagerClosed(RuntimeError):
    """An in-flight upload reached admission after shutdown started."""


class _PendingQueue(queue.Queue):
    def discard(self, key):
        # Synchronize with Queue.get. A dequeued item is still owned by the worker.
        with self.mutex:
            try:
                self.queue.remove(key)
            except ValueError:
                return
            self.unfinished_tasks -= 1
            if not self.unfinished_tasks:
                self.all_tasks_done.notify_all()
            self.not_full.notify()


class JobManager:
    """Single-worker bounded conversion queue with explicit job state transitions."""

    TERMINAL = {"completed", "failed", "cancelled"}

    def __init__(self, settings: Settings, registry: FormatRegistry, database: HistoryDatabase):
        self.settings = settings
        self.tools = builtins()
        self.registry = registry
        self.database = database
        self.imports = Imports(settings.import_dir)
        self.results_lock = threading.RLock()
        self._leases = {}
        self._jobs: dict[str, dict[str, Any]] = {}
        self._runtime_profiles: dict[str, FormatProfile] = {}
        self._lock = threading.RLock()
        self._queue = _PendingQueue(maxsize=settings.max_queue_size)
        self._stop_event = threading.Event()
        self._logger = logging.getLogger("batchconv.jobs")
        self._worker = threading.Thread(target=self._worker_loop, name="batchconv-worker", daemon=True)
        self._restore_jobs()
        self._recover_deletions()
        self._worker.start()

    def _restore_jobs(self) -> None:
        for row in self.database.restore_jobs():
            job = dict(row)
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
                self.database.upsert_job(job)
            self._jobs[job["job_id"]] = job

    def has_job(self, job_id):
        with self._lock:
            return job_id in self._jobs

    def queue_available(self) -> bool:
        with self._lock:
            active = sum(1 for job in self._jobs.values() if job["status"] not in self.TERMINAL)
            return (
                not self._stop_event.is_set()
                and self._queue.qsize() < self.settings.max_queue_size
                and active < self.settings.max_active_jobs
            )

    def enqueue(
        self,
        original_name: str,
        profile: FormatProfile,
        source_path: Path,
        input_bytes: int,
        *,
        job_type: str = "convert",
        provider: str = "local",
        retain_import: bool = False,
        job_metadata: dict[str, Any] | None = None,
        module_id: str | None = None,
        source_identity: tuple[int, ...] | None = None,
    ) -> dict[str, Any]:
        if provider != "local":
            raise ValueError("invalid_provider")
        if module_id is None:
            module_id = "encoder" if job_type.startswith("encoder_") else "converter"
        self.tools.resolve(module_id, job_type)
        job_id = uuid.uuid4().hex
        stem = Path(original_name).stem[:100] or "converted"
        output_name = f"{stem}.{profile.output_extension}"
        shared = source_path.parent.parent == self.settings.import_dir
        job_dir = self.settings.work_dir / job_id if shared else source_path.parent
        result_relpath = f"results/{job_id}.{profile.output_extension}"
        job: dict[str, Any] = {
            "job_id": job_id,
            "original_name": original_name,
            "output_name": output_name,
            "profile_id": profile.profile_id,
            "job_type": job_type,
            "provider": provider,
            "job_metadata": dict(job_metadata or {}),
            "result_metadata": {},
            "status": "queued",
            "progress": 0.0,
            "stage": "queued",
            "created_at": utc_now(),
            "updated_at": utc_now(),
            "elapsed_seconds": 0.0,
            "eta_seconds": None,
            "output_relpath": result_relpath,
            "output_bytes": 0,
            "error_code": None,
            "error_message": None,
            "input_bytes": input_bytes,
            "source_path": source_path,
            "module_id": module_id,
            "source_identity": source_identity,
            "job_dir": job_dir,
            "process": None,
            "cancel_event": threading.Event(),
            "pause_event": threading.Event(),
        }
        with self._lock:
            if self._stop_event.is_set():
                raise ManagerClosed("app_closed")
            active_jobs = [
                existing for existing in self._jobs.values() if existing["status"] not in self.TERMINAL
            ]
            active = len(active_jobs)
            pending_bytes = sum(int(existing.get("input_bytes") or 0) for existing in active_jobs)
            if (
                self._queue.qsize() >= self.settings.max_queue_size
                or active >= self.settings.max_active_jobs
                or pending_bytes + input_bytes > self.settings.max_pending_bytes
            ):
                raise queue.Full
            if shared:
                key = source_path.parent.name
                job_dir.mkdir(mode=0o700)
                try:
                    self.imports.acquire(key, job_id, original_name)
                    self._leases[job_id] = key
                except Exception:
                    job_dir.rmdir()
                    raise
            self._jobs[job_id] = job
            # Freeze the profile at admission, even if the registry changes before the worker starts.
            self._runtime_profiles[job_id] = profile
            try:
                self.database.upsert_job(job)
                self._queue.put_nowait(job_id)
            except queue.Full:
                # Keep SAF imports intact so the UI can retry after the queue drains.
                if shared:
                    self._release(job_id)
                    shutil.rmtree(job_dir, ignore_errors=True)
                self._jobs.pop(job_id, None)
                self._runtime_profiles.pop(job_id, None)
                try:
                    self.database.delete_job(job_id)
                except Exception:
                    self._logger.exception("Could not roll back a full-queue job")
                raise
            except Exception:
                if shared:
                    self._release(job_id)
                    shutil.rmtree(job_dir, ignore_errors=True)
                self._jobs.pop(job_id, None)
                self._runtime_profiles.pop(job_id, None)
                try:
                    self.database.delete_job(job_id)
                except Exception:
                    self._logger.exception("Could not roll back a partially enqueued job")
                shutil.rmtree(job_dir, ignore_errors=True)
                raise
            # A direct, one-shot manager call transfers ownership only on success.
            if shared and not retain_import and not job_type.startswith("encoder_"):
                self.imports.request_delete(key)
            return self.status(job_id) or {}

    def _persist(self, job: dict[str, Any]) -> None:
        job["updated_at"] = utc_now()
        self.database.upsert_job(job)

    def _release(self, job_id):
        with self._lock:
            key = self._leases.pop(job_id, None)
        if key:
            try:
                self.imports.release(key, job_id)
            except OSError:
                self._logger.warning("Could not remove pending import for %s", job_id)

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                job_id = self._queue.get(timeout=0.3)
            except queue.Empty:
                continue
            try:
                self._run_job(job_id)
            except Exception as exc:
                # A database or setup exception must fail one job, not kill the sole worker.
                self._logger.error("Unhandled worker error for job %s (%s)", job_id, type(exc).__name__)
                self._fail_unhandled_job(job_id, exc)
            finally:
                self._release(job_id)
                self._queue.task_done()

    def _run_job(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job["status"] in self.TERMINAL:
                return
            if job["cancel_event"].is_set() or job["status"] == "cancelling":
                self._runtime_profiles.pop(job_id, None)
                job["status"] = "cancelled"
                job["stage"] = "cancelled"
                job["error_code"] = "cancelled"
                job["error_message"] = None
                shutil.rmtree(job.get("job_dir", Path("/nonexistent")), ignore_errors=True)
                self._persist(job)
                return
            profile = self._runtime_profiles.get(job_id) or self.registry.get(job["profile_id"])
            if profile is None:
                self._runtime_profiles.pop(job_id, None)
                job["status"] = "failed"
                job["stage"] = "failed"
                job["error_code"] = "profile_unavailable"
                job["error_message"] = "This conversion profile is not available in this build."
                self._persist(job)
                shutil.rmtree(job.get("job_dir", Path("/nonexistent")), ignore_errors=True)
                return
            job["status"] = "processing"
            job["stage"] = "preparing"
            job["progress"] = None
            job["eta_seconds"] = None
            started = time.monotonic()
            job["started_monotonic"] = started
            job["total_paused_seconds"] = 0.0
            job["pause_started_monotonic"] = None
            source = Path(job["source_path"])
            final_path = self.settings.data_dir / job["output_relpath"]
            partial_path = job["job_dir"] / f"output.{profile.output_extension}.part"
            final_path.parent.mkdir(parents=True, exist_ok=True)
            self._persist(job)

        try:
            if job["cancel_event"].is_set():
                raise InterruptedError("cancelled")
            if (
                not (
                    path_is_inside(self.settings.work_dir, source)
                    or path_is_inside(self.settings.import_dir, source)
                )
                or not source.is_file()
            ):
                raise ValueError("source_unavailable")
            if partial_path.exists():
                partial_path.unlink()
            reserve_bytes = max(
                self.settings.min_free_bytes, min(self.settings.max_file_bytes, int(job["input_bytes"] or 0))
            )
            if shutil.disk_usage(job["job_dir"]).free < reserve_bytes + self.settings.min_free_bytes:
                raise RuntimeError("insufficient_storage")
            if job.get("source_identity") is not None and file_identity(source) != job["source_identity"]:
                raise ValueError("source_unavailable")
            context = _MediaRun(self, job, source, partial_path, profile)
            self.tools.process(job["module_id"], job["job_type"], profile, context)
            if job.get("source_identity") is not None and file_identity(source) != job["source_identity"]:
                raise ValueError("source_unavailable")
            elapsed = max(0.0, time.monotonic() - started - float(job.get("total_paused_seconds") or 0.0))

            if job["cancel_event"].is_set():
                raise InterruptedError("cancelled")
            if not partial_path.is_file() or partial_path.stat().st_size <= 0:
                raise RuntimeError("empty_output")
            identity = file_identity(partial_path)
            checksum = _digest(partial_path, identity, job["cancel_event"])
            # Publish the verified output and the completed state under the same lock. A
            # concurrent cancel can therefore happen either before commit (cancel wins) or
            # after completion (the API rejects it), never in between.
            with self._lock:
                current = self._jobs[job_id]
                if current["cancel_event"].is_set() or current["status"] == "cancelling":
                    raise InterruptedError("cancelled")
                if file_identity(partial_path) != identity:
                    raise RuntimeError("result_verification_failed")
                os.replace(partial_path, final_path)
                if not path_is_inside(self.settings.result_dir, final_path) or final_path.stat().st_size <= 0:
                    final_path.unlink(missing_ok=True)
                    raise RuntimeError("result_verification_failed")
                completed_state = dict(current)
                completed_state.update(
                    {
                        "status": "completed",
                        "stage": "completed",
                        "progress": 100.0,
                        "elapsed_seconds": elapsed,
                        "eta_seconds": 0.0,
                        "output_bytes": identity[2],
                        "job_metadata": {**current["job_metadata"], "output_sha256": checksum},
                        "error_code": None,
                        "error_message": None,
                        "process": None,
                        "source_path": None,
                        "updated_at": utc_now(),
                        "result_metadata": job.get("result_metadata") or {},
                    }
                )
                self.database.upsert_job(completed_state)
                shutil.rmtree(job["job_dir"], ignore_errors=True)
                self._release(job_id)
                current.update(completed_state)
            with self._lock:
                self._runtime_profiles.pop(job_id, None)
        except InterruptedError:
            self._release(job_id)
            partial_path.unlink(missing_ok=True)
            shutil.rmtree(job.get("job_dir", Path("/nonexistent")), ignore_errors=True)
            with self._lock:
                current = self._jobs.get(job_id)
                if current:
                    current.update(
                        {
                            "status": "cancelled",
                            "stage": "cancelled",
                            "progress": None,
                            "eta_seconds": None,
                            "error_code": "cancelled",
                            "error_message": None,
                            "process": None,
                        }
                    )
                    self._persist(current)
            with self._lock:
                self._runtime_profiles.pop(job_id, None)
        except Exception as exc:
            partial_path.unlink(missing_ok=True)
            if path_is_inside(self.settings.result_dir, final_path):
                final_path.unlink(missing_ok=True)
            shutil.rmtree(job["job_dir"], ignore_errors=True)
            self._release(job_id)
            if job["cancel_event"].is_set():
                with self._lock:
                    self._runtime_profiles.pop(job_id, None)
                    current = self._jobs.get(job_id)
                    if current:
                        current.update(
                            {
                                "status": "cancelled",
                                "stage": "cancelled",
                                "progress": None,
                                "eta_seconds": None,
                                "error_code": "cancelled",
                                "error_message": None,
                                "process": None,
                            }
                        )
                        self._persist(current)
                return
            # Do not leak paths, FFmpeg stderr, or stack traces through the public API.
            code = resource_error(exc) or (
                str(exc)
                if str(exc)
                in {
                    "invalid_image",
                    "image_too_large",
                    "source_unavailable",
                    "ffmpeg_unavailable",
                    "conversion_timeout",
                    "ffmpeg_failed",
                    "pass_stats_invalid",
                    "output_verification_failed",
                    "empty_output",
                    "insufficient_storage",
                    "insufficient_memory",
                    "result_verification_failed",
                    "profile_unavailable",
                    "unknown_converter",
                    "animated_image_unsupported",
                    "output_too_large",
                    "analysis_unavailable",
                    "no_video_stream",
                    "video_dimensions_unknown",
                    "invalid_encoder_options",
                    "invalid_encoder_job_type",
                    "audio_encoder_unavailable",
                    "invalid_resolution",
                    "invalid_fps",
                    "invalid_audio_bitrate",
                    "invalid_speed_preset",
                    "invalid_target_size",
                    "target_size_impossible_audio_budget",
                    "duration_unknown_target_size_unavailable",
                    "hdr_requires_explicit_policy",
                    "hdr_tonemap_unavailable",
                    "lossless_profile_unavailable",
                    "muxer_unavailable",
                    "h264_encoder_unavailable",
                    "invalid_import_id",
                    "import_not_found",
                    "invalid_output_profile",
                    "invalid_media_file",
                    "unsupported_video_format",
                    "target_size_too_aggressive",
                    "analysis_failed",
                    "hdr_source_requires_explicit_output_policy",
                    "source_bit_depth_will_be_reduced_by_default_8bit_profile",
                    "invalid_provider",
                }
                else "conversion_failed"
            )
            with self._lock:
                current = self._jobs.get(job_id)
                if current:
                    current.update(
                        {
                            "status": "failed",
                            "stage": "failed",
                            "progress": None,
                            "eta_seconds": None,
                            "error_code": code,
                            "error_message": self._friendly_error(code),
                            "process": None,
                        }
                    )
                    self._persist(current)
            with self._lock:
                self._runtime_profiles.pop(job_id, None)

    def _fail_unhandled_job(self, job_id: str, error: Exception) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job["status"] in self.TERMINAL:
                return
            self._release(job_id)
            self._runtime_profiles.pop(job_id, None)
            job_dir = job.get("job_dir")
            if job_dir:
                try:
                    shutil.rmtree(job_dir, ignore_errors=True)
                except OSError:
                    pass
            output_relpath = job.get("output_relpath")
            if output_relpath:
                output = self.settings.data_dir / output_relpath
                if path_is_inside(self.settings.result_dir, output):
                    output.unlink(missing_ok=True)
            code = resource_error(error) or "internal_error"
            job.update(
                {
                    "status": "failed",
                    "stage": "failed",
                    "progress": None,
                    "eta_seconds": None,
                    "error_code": code,
                    "error_message": self._friendly_error(code),
                    "process": None,
                    "source_path": None,
                    "updated_at": utc_now(),
                }
            )
            try:
                self.database.upsert_job(job)
            except Exception:
                self._logger.exception("Could not persist failure state for job %s", job_id)
            self._runtime_profiles.pop(job_id, None)

    def _optional_duration(self, source: Path) -> float | None:
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            return None
        try:
            result = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(source),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=12,
                check=False,
            )
            if result.returncode == 0:
                duration = float(result.stdout.strip())
                return duration if duration > 0 else None
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        return None

    @staticmethod
    def _friendly_error(code: str) -> str:
        messages = {
            "pass_stats_invalid": "The first pass produced incomplete statistics. Retry encoding.",
            "invalid_image": "The selected file is not a supported image.",
            "image_too_large": "The image exceeds the safe pixel limit for this device.",
            "ffmpeg_unavailable": "The media engine is unavailable in this build.",
            "conversion_timeout": "Conversion exceeded the configured time limit.",
            "insufficient_memory": "Not enough RAM. Close other apps or choose a smaller file.",
            "insufficient_storage": "There is not enough free space to finish this conversion.",
            "output_verification_failed": "The generated file could not be decoded after conversion.",
            "animated_image_unsupported": "Animated images are not supported by this conversion profile.",
            "output_too_large": "The converted output exceeds the configured size limit.",
            "hdr_requires_explicit_policy": "The source is HDR. Choose an explicit HDR-preservation or SDR tone-mapping policy.",
            "hdr_tonemap_unavailable": "This build does not include the filters required for HDR tone mapping.",
            "duration_unknown_target_size_unavailable": "Target-size mode needs a reliable duration and cannot be planned for this file.",
            "target_size_impossible_audio_budget": "The target size is too small for the selected audio bitrate and duration.",
            "lossless_profile_unavailable": "Strict lossless encoding is not available in this build.",
            "analysis_unavailable": "The video metadata could not be analysed on this device.",
            "internal_error": "The conversion engine encountered an internal error. The original has been kept.",
        }
        return messages.get(code, "The file could not be converted. The original file has been kept.")

    def status(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            state = {
                "job_id": job["job_id"],
                "original_name": job["original_name"],
                "output_name": job.get("output_name"),
                "profile_id": job["profile_id"],
                "status": job["status"],
                "progress": job.get("progress"),
                "stage": job.get("stage"),
                "elapsed_seconds": round(float(job.get("elapsed_seconds") or 0), 1),
                "eta_seconds": None
                if job.get("eta_seconds") is None
                else round(float(job["eta_seconds"]), 1),
                "output_bytes": int(job.get("output_bytes") or 0),
                "error_code": job.get("error_code"),
                "error_message": job.get("error_message"),
                "created_at": job.get("created_at"),
                "job_type": job.get("job_type", "convert"),
                "provider": job.get("provider", "local"),
                "result_metadata": job.get("result_metadata") or {},
                "can_pause": bool(
                    job["status"] == "processing"
                    and job["stage"] != "verifying"
                    and job.get("process") is not None
                    and job["process"].poll() is None
                    and os.name == "posix"
                ),
                "can_resume": bool(
                    job["status"] == "paused"
                    and job.get("process") is not None
                    and job["process"].poll() is None
                    and os.name == "posix"
                ),
                "can_cancel": bool(job["status"] not in self.TERMINAL and job["status"] != "cancelling"),
            }

        # Project availability for legacy clients without mutating terminal execution state.
        if state["status"] == "completed" and not self._valid_output(job):
            state.update(
                status="failed",
                stage="failed",
                progress=None,
                error_code="result_unavailable",
                error_message="The converted output is no longer available.",
            )
        return state

    def snapshot(self, ref) -> JobSnapshot | None:
        """Revisions are local to this manager's lifetime. Legacy HTTP keeps 0–100."""
        with self._lock:
            job = self._jobs.get(ref.job_id)
            if not job or job.get("provider", "local") != ref.provider_id:
                return None
            current = self.status(ref.job_id)
            progress = current["progress"]
            fields = (
                current["status"],
                current["stage"],
                None if progress is None else progress / 100,
                current["can_pause"],
                current["can_resume"],
                current["can_cancel"],
                current["output_bytes"],
                current["error_code"],
                job["updated_at"],
                current["job_type"],
                job.get("module_id")
                or ("encoder" if current["job_type"].startswith("encoder_") else "converter"),
                current["elapsed_seconds"],
                current["eta_seconds"],
            )
            if fields != job.get("_last_snapshot"):
                job["_last_snapshot"] = fields
                job["_revision"] = job.get("_revision", 0) + 1
            return JobSnapshot(ref, job["_revision"], *fields)

    def _output_path(self, job):
        # Only manage our own flat result files, never arbitrary database paths.
        rel = job.get("output_relpath") or ""
        if not isinstance(rel, str) or not re.fullmatch(r"results/[a-f0-9]{32}[.][a-zA-Z0-9]{1,16}", rel):
            return None
        path = self.settings.data_dir / rel
        if path.stem != job["job_id"] or path.parent.is_symlink():
            return None
        return path

    def _valid_output(self, job):
        path = self._output_path(job)
        if path is None:
            return False
        try:
            identity = file_identity(path)
            if not identity[2] or identity[2] != job.get("output_bytes"):
                return False
            metadata = job.get("job_metadata") or {}
            # Pre-integrity history only recorded the expected length.
            if "output_sha256" in metadata and job.get("_verified") != identity:
                if _digest(path, identity) != metadata["output_sha256"]:
                    return False
                job["_verified"] = identity
            return True
        except (ValueError, OSError, RuntimeError):
            return False

    def get_output(self, job_id: str) -> tuple[Path, dict[str, Any]] | None:
        with self.results_lock:
            state = self.status(job_id)
            if state and state["status"] == "completed":
                return self._output_path(self._jobs[job_id]), state
            return None

    def all_statuses(self) -> list[dict[str, Any]]:
        with self._lock:
            ids = list(self._jobs)
        return [status for job_id in ids if (status := self.status(job_id)) is not None]

    def _recover_deletions(self):
        root = self.settings.result_dir
        if root.is_symlink():
            return
        for pending in root.glob("*.deleting"):
            if not re.fullmatch(r"[a-f0-9]{32}[.][a-zA-Z0-9]{1,16}[.]deleting", pending.name):
                continue
            output = pending.with_suffix("")
            job = self._jobs.get(output.stem)
            try:
                if pending.is_symlink() or not pending.is_file():
                    continue
                if job is None:
                    pending.unlink()
                elif self._output_path(job) == output and not os.path.lexists(output):
                    pending.rename(output)
            except OSError:
                self._logger.warning("Could not recover a pending result deletion")

    def clear_terminal_history(self) -> int:
        """SQLite commit decides whether staged private files are restored or removed."""
        with self.results_lock, self._lock:
            self._recover_deletions()
            ids = [key for key, job in self._jobs.items() if job["status"] in self.TERMINAL]
            try:
                for key in ids:
                    path = self._output_path(self._jobs[key])
                    if path is None:
                        continue
                    pending = path.with_name(path.name + ".deleting")
                    if os.path.lexists(pending) or path.is_symlink():
                        raise OSError("result_cleanup_conflict")
                    try:
                        file_identity(path)
                    except ValueError:
                        if os.path.lexists(path):
                            raise OSError("unexpected_result_type") from None
                        continue
                    path.rename(pending)
                self.database.delete_jobs(ids)
            except Exception:
                self._recover_deletions()
                raise
            for key in ids:
                self._runtime_profiles.pop(key, None)
                self._jobs.pop(key)
            self._recover_deletions()
            return len(ids)

    def control(self, job_id: str, action: str) -> tuple[bool, str]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return False, "job_not_found"
            status = job["status"]
            process = job.get("process")
            if action == "pause":
                if (
                    status != "processing"
                    or job["stage"] == "verifying"
                    or process is None
                    or process.poll() is not None
                    or os.name != "posix"
                ):
                    return False, "invalid_transition"
                try:
                    process.send_signal(signal.SIGSTOP)
                except (OSError, ProcessLookupError):
                    return False, "process_not_running"
                job["pause_event"].set()
                job["pause_started_monotonic"] = time.monotonic()
                job["status"] = "paused"
                job["paused_stage"] = job["stage"]
                job["stage"] = "paused"
                self._persist(job)
                return True, "ok"
            if action == "resume":
                if status != "paused" or process is None or process.poll() is not None or os.name != "posix":
                    return False, "invalid_transition"
                try:
                    process.send_signal(signal.SIGCONT)
                except (OSError, ProcessLookupError):
                    return False, "process_not_running"
                job["pause_event"].clear()
                pause_started = job.get("pause_started_monotonic")
                if pause_started is not None:
                    job["total_paused_seconds"] = float(job.get("total_paused_seconds") or 0.0) + max(
                        0.0, time.monotonic() - float(pause_started)
                    )
                job["pause_started_monotonic"] = None
                job["status"] = "processing"
                job["stage"] = job.pop("paused_stage", "encoding")
                self._persist(job)
                return True, "ok"
            if action == "cancel":
                if status in self.TERMINAL or status == "cancelling":
                    return False, "invalid_transition"
                job["cancel_event"].set()
                if process is None and status == "queued":
                    self._queue.discard(job_id)
                    self._release(job_id)
                    self._runtime_profiles.pop(job_id, None)
                    # The worker skips terminal jobs; no conversion can be reading this folder yet.
                    job["status"] = "cancelled"
                    job["stage"] = "cancelled"
                    job["progress"] = None
                    job["error_code"] = "cancelled"
                    job["error_message"] = None
                    shutil.rmtree(job.get("job_dir", Path("/nonexistent")), ignore_errors=True)
                elif process is None:
                    # The worker may be validating an image or probing input. Keep the input
                    # until it observes cancel_event and performs its own cleanup.
                    job["status"] = "cancelling"
                    job["stage"] = "cancelling"
                else:
                    if status == "paused" and os.name == "posix":
                        try:
                            process.send_signal(signal.SIGCONT)
                        except (OSError, ProcessLookupError):
                            pass
                    job["status"] = "cancelling"
                    try:
                        process.terminate()
                    except (OSError, ProcessLookupError):
                        pass
                self._persist(job)
                return True, "ok"
            return False, "invalid_action"

    def create_archive(self, job_ids: list[str]) -> tuple[str, Path] | tuple[None, str]:
        with self.results_lock:
            return self._archive(job_ids)

    def _archive(self, job_ids):
        if not job_ids or len(job_ids) > self.settings.max_batch_files:
            return None, "invalid_job_count"
        if any(
            not isinstance(item, str)
            or len(item) != 32
            or any(char not in "0123456789abcdef" for char in item.lower())
            for item in job_ids
        ):
            return None, "invalid_job_ids"
        try:
            unique_ids = list(dict.fromkeys(job_ids))
            outputs = []
            total_bytes = 0
            for job_id in unique_ids:
                item = self.get_output(job_id)
                if not item:
                    return None, "job_result_not_ready"
                path, status = item
                total_bytes += file_identity(path)[2]
                if total_bytes > self.settings.max_archive_bytes:
                    return None, "archive_too_large"
                outputs.append((path, status["output_name"]))
            if shutil.disk_usage(self.settings.archive_dir).free < total_bytes + self.settings.min_free_bytes:
                return None, "insufficient_storage"
        except ContractError:
            return None, "job_result_not_ready"
        except (MemoryError, OSError) as exc:
            return None, resource_error(exc) or "archive_creation_failed"
        archive_id = uuid.uuid4().hex
        archive_path = self.settings.archive_dir / f"{archive_id}.zip"
        try:
            with zipfile.ZipFile(
                archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
            ) as archive:
                used_names: set[str] = set()
                for path, name in outputs:
                    safe_name = safe_display_name(name)
                    candidate = safe_name
                    counter = 1
                    while candidate in used_names:
                        stem, suffix = os.path.splitext(safe_name)
                        candidate = f"{stem}_{counter}{suffix}"
                        counter += 1
                    used_names.add(candidate)
                    before = file_identity(path)
                    archive.write(path, arcname=candidate)
                    if before != file_identity(path) or not self.get_output(path.stem):
                        raise OSError("result_changed")
            if archive_path.stat().st_size <= 0:
                raise OSError("empty archive")
            if archive_path.stat().st_size > self.settings.max_archive_bytes:
                archive_path.unlink()
                return None, "archive_too_large"
            with zipfile.ZipFile(archive_path) as archive:
                if archive.testzip() is not None:
                    raise OSError("bad CRC")
            return archive_id, archive_path
        except Exception as exc:
            archive_path.unlink(missing_ok=True)
            return None, resource_error(exc) or "archive_creation_failed"

    def _close_job(self, job):
        self._runtime_profiles.pop(job["job_id"], None)
        self._release(job["job_id"])
        job["status"] = "cancelled"
        job["stage"] = "app_closed"
        job["progress"] = None
        job["eta_seconds"] = None
        job["error_code"] = "app_closed"
        job["error_message"] = "The app was closed before this conversion finished."
        shutil.rmtree(job.get("job_dir", Path("/nonexistent")), ignore_errors=True)
        self._persist(job)

    def close(self, timeout: float = 8.0) -> None:
        with self._lock:
            self._stop_event.set()
            processes = []
            for job in self._jobs.values():
                if job["status"] in self.TERMINAL:
                    continue
                job["cancel_event"].set()
                if job["status"] == "queued":
                    # The active worker may outlive join(timeout). It cannot
                    # drain pending jobs once shutdown begins.
                    self._queue.discard(job["job_id"])
                    self._close_job(job)
                    continue
                process = job.get("process")
                if process is not None and process.poll() is None:
                    if job.get("status") == "paused" and os.name == "posix":
                        try:
                            process.send_signal(signal.SIGCONT)
                        except (OSError, ProcessLookupError):
                            pass
                    try:
                        process.terminate()
                    except (OSError, ProcessLookupError):
                        pass
                    processes.append(process)

        for process in processes:
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                    process.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    pass

        if self._worker.is_alive():
            self._worker.join(timeout=timeout)

        if self._worker.is_alive():
            return
        with self._lock:
            for job in self._jobs.values():
                self._release(job["job_id"])
                if job["status"] not in self.TERMINAL:
                    self._close_job(job)


class _MediaRun:
    """One worker attempt. Tools select operations, the worker controls private I/O."""

    def __init__(self, manager, job, source, partial_path, profile):
        self.manager = manager
        self.job = job
        self.source = source
        self.partial_path = partial_path
        self.profile = profile

    def image(self):
        manager, job = self.manager, self.job
        source, partial_path, profile = self.source, self.partial_path, self.profile
        with manager._lock:
            job["stage"] = "converting_image"
            manager._persist(job)
        return convert_image(
            source,
            partial_path,
            profile,
            manager.settings.max_image_pixels,
            job["cancel_event"],
            job["original_name"],
        )

    def verify_image(self, size):
        manager, partial_path, profile = self.manager, self.partial_path, self.profile
        if partial_path.is_symlink() or not path_is_inside(self.job["job_dir"], partial_path):
            raise RuntimeError("output_verification_failed")
        if partial_path.is_file() and partial_path.stat().st_size > manager.settings.max_output_bytes:
            raise ValueError("output_too_large")
        verify_image_output(partial_path, profile.pillow_format or "", size)

    def media(self, *, two_pass):
        manager, job = self.manager, self.job
        source, partial_path, profile = self.source, self.partial_path, self.profile
        job_id = job["job_id"]
        if not manager.registry.ffmpeg_path:
            raise RuntimeError("ffmpeg_unavailable")
        if job["cancel_event"].is_set():
            raise InterruptedError("cancelled")
        encoder_analysis = (job.get("job_metadata") or {}).get("source_analysis") or {}
        duration = encoder_analysis.get("duration_seconds") or manager._optional_duration(source)
        stage_marker = {"value": "encoding"}
        with manager._lock:
            job["stage"] = stage_marker["value"]
            manager._persist(job)

        def update_progress(progress: float | None, elapsed_s: float, eta: float | None) -> None:
            with manager._lock:
                current = manager._jobs.get(job_id)
                if not current or current["status"] != "processing":
                    return
                now = time.monotonic()
                paused_total = float(current.get("total_paused_seconds") or 0.0)
                pause_started = current.get("pause_started_monotonic")
                if pause_started is not None:
                    paused_total += max(0.0, now - float(pause_started))
                active_elapsed = max(0.0, now - float(current.get("started_monotonic", now)) - paused_total)
                current["progress"] = progress
                current["elapsed_seconds"] = active_elapsed
                current["eta_seconds"] = (
                    (active_elapsed * (100.0 / progress - 1.0)) if progress and progress > 0 else None
                )
                current["stage"] = stage_marker["value"]
                manager._persist(current)

        def set_process(process: subprocess.Popen) -> None:
            with manager._lock:
                current = manager._jobs.get(job_id)
                if current:
                    current["process"] = process
                    try:
                        if current["cancel_event"].is_set() and process.poll() is None:
                            process.terminate()
                        elif (
                            current["pause_event"].is_set() and os.name == "posix" and process.poll() is None
                        ):
                            process.send_signal(signal.SIGSTOP)
                    except (OSError, ProcessLookupError):
                        pass

        if two_pass:
            stage_marker["value"] = "encoding_pass1"
            passlog = job["job_dir"] / "ffmpeg-pass"
            pass1, pass2 = build_target_size_commands(
                manager.registry.ffmpeg_path, source, partial_path, passlog, profile
            )
            with manager._lock:
                job["stage"] = stage_marker["value"]
                manager._persist(job)
            run_ffmpeg(
                manager.registry.ffmpeg_path,
                source,
                partial_path,
                profile,
                manager.settings.process_timeout_seconds,
                job["cancel_event"],
                update_progress,
                job["pause_event"],
                set_process,
                duration,
                None,
                command_override=pass1,
                progress_scale=0.5,
                progress_offset=0.0,
            )
            if job["cancel_event"].is_set():
                raise InterruptedError("cancelled")
            check_pass_stats(passlog, job["job_metadata"]["options"]["pass_encoder"], job["cancel_event"])
            target_bytes = int(job["job_metadata"].get("target_size_bytes") or 0)
            if shutil.disk_usage(job["job_dir"]).free < target_bytes + manager.settings.min_free_bytes:
                raise RuntimeError("insufficient_storage")
            stage_marker["value"] = "encoding_pass2"
            with manager._lock:
                current = manager._jobs.get(job_id)
                if current:
                    current["progress"] = 50.0
                    current["stage"] = stage_marker["value"]
                    manager._persist(current)
            run_ffmpeg(
                manager.registry.ffmpeg_path,
                source,
                partial_path,
                profile,
                manager.settings.process_timeout_seconds,
                job["cancel_event"],
                update_progress,
                job["pause_event"],
                set_process,
                duration,
                manager.settings.max_output_bytes,
                command_override=pass2,
                progress_scale=0.5,
                progress_offset=50.0,
            )
        else:
            run_ffmpeg(
                manager.registry.ffmpeg_path,
                source,
                partial_path,
                profile,
                manager.settings.process_timeout_seconds,
                job["cancel_event"],
                update_progress,
                job["pause_event"],
                set_process,
                duration,
                manager.settings.max_output_bytes,
            )
        self._set_process = set_process

    def verify_media(self):
        manager, job = self.manager, self.job
        source, partial_path, profile = self.source, self.partial_path, self.profile
        set_process = self._set_process
        with manager._lock:
            job.update(stage="verifying", process=None, eta_seconds=None)
            manager._persist(job)
        if job["cancel_event"].is_set():
            raise InterruptedError("cancelled")
        if partial_path.is_symlink() or not path_is_inside(job["job_dir"], partial_path):
            raise RuntimeError("output_verification_failed")
        if partial_path.stat().st_size > manager.settings.max_output_bytes:
            raise ValueError("output_too_large")
        timeout = manager.settings.process_timeout_seconds
        verify_media_output(
            manager.registry.ffmpeg_path, partial_path, timeout, set_process, job["cancel_event"]
        )
        job["result_metadata"] = verify_profile(
            manager.registry.ffmpeg_path,
            source,
            partial_path,
            profile,
            job["job_metadata"],
            set_process,
            timeout,
        )

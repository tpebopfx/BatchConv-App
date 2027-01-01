"""Execution and verification of a single, already admitted job."""

from __future__ import annotations

import shutil
import subprocess
import time

from ..converters import convert_image, run_ffmpeg, verify_image_output, verify_media_output
from ..encoder import build_target_size_commands, check_pass_stats
from ..storage.files import path_is_inside
from ..verification import verify_profile
from .control import attach


class MediaRun:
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
                    attach(current, process)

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

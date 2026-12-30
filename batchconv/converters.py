from __future__ import annotations

import queue
import subprocess
import threading
import time
import warnings
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .encoder import _probe_with_ffprobe, main_video_stream, mpeg4_timing
from .formats import IMAGE_READERS, FormatProfile, engine_path


def convert_image(
    source: Path,
    destination: Path,
    profile: FormatProfile,
    max_pixels: int,
    cancel_event=None,
    original_name=None,
) -> tuple[int, int]:
    if cancel_event and cancel_event.is_set():
        raise InterruptedError("cancelled")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            allowed = IMAGE_READERS.get(Path(original_name or source).suffix.lower())
            if original_name and not allowed:
                raise ValueError("invalid_image")
            with Image.open(
                source, formats=(allowed,) if allowed else tuple(IMAGE_READERS.values())
            ) as opened:
                if getattr(opened, "is_animated", False):
                    raise ValueError("animated_image_unsupported")
                if opened.width * opened.height > max_pixels:
                    raise ValueError("image_too_large")
                opened.load()
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("cancelled")
                image = ImageOps.exif_transpose(opened)
                output_format = profile.pillow_format
                if output_format is None:
                    raise ValueError("invalid_image_profile")
                save_options = {}
                icc_profile = opened.info.get("icc_profile")
                if icc_profile and output_format in {"PNG", "JPEG", "WEBP"}:
                    save_options["icc_profile"] = icc_profile
                if output_format in {"JPEG", "BMP"}:
                    rgba = image.convert("RGBA")
                    background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    image = Image.alpha_composite(background, rgba).convert("RGB")
                    if output_format == "JPEG":
                        save_options.update({"quality": 92, "optimize": True})
                elif output_format == "WEBP":
                    save_options.update({"quality": 90, "method": 4})
                image.save(destination, format=output_format, **save_options)
                return image.size
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("image_too_large") from exc
    except UnidentifiedImageError as exc:
        raise ValueError("invalid_image") from exc


def parse_ffmpeg_progress_line(line: str) -> tuple[str, str] | None:
    line = line.strip()
    if not line or "=" not in line:
        return None
    key, value = line.split("=", 1)
    return key.strip(), value.strip()


def run_ffmpeg(
    executable: str,
    source: Path,
    destination: Path,
    profile: FormatProfile,
    timeout_seconds: int,
    cancel_event,
    progress_callback: Callable[[float | None, float, float | None], None],
    pause_event,
    process_callback: Callable[[subprocess.Popen], None],
    duration_seconds: float | None = None,
    max_output_bytes: int | None = None,
    command_override: list[str] | None = None,
    progress_scale: float = 1.0,
    progress_offset: float = 0.0,
    stage_name: str = "encoding",
) -> None:
    """Run FFmpeg with bounded progress communication and cancellable timeouts.

    `command_override` is reserved for server-generated, closed-profile commands such as
    the two passes of target-size encoding. User-provided raw arguments are never accepted.
    """
    command = (
        list(command_override)
        if command_override is not None
        else [
            executable,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(source),
            "-progress",
            "pipe:1",
            "-nostats",
            *profile.ffmpeg_args,
        ]
    )
    if command_override is None:
        if profile.profile_id == "video_mp4_mpeg4_aac" and (probe := engine_path("ffprobe")):
            streams = _probe_with_ffprobe(source, probe)["streams"]
            track = main_video_stream(streams)
            command.extend(mpeg4_timing(track))
        if profile.muxer:
            command += ["-f", profile.muxer]
        command.append(str(destination))
    else:
        if not command or command[0] != executable:
            raise ValueError("invalid_ffmpeg_command")
        # Progress flags are inserted immediately before the output path or null sink.
        command[-1:-1] = ["-progress", "pipe:1", "-nostats"]

    # Fail instead of silently skipping damaged input packets in either pass.
    command[1:1] = ["-xerror", "-err_detect", "crccheck+explode"]
    started = time.monotonic()
    paused_total = 0.0
    pause_started: float | None = None
    messages: queue.Queue[str | None] = queue.Queue(maxsize=128)

    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        close_fds=True,
    )

    def read_progress() -> None:
        try:
            if process.stdout is not None:
                for line in process.stdout:
                    # Progress is lossy telemetry: discard the oldest item if the queue fills.
                    try:
                        messages.put_nowait(line)
                    except queue.Full:
                        try:
                            messages.get_nowait()
                        except queue.Empty:
                            pass
                        try:
                            messages.put_nowait(line)
                        except queue.Full:
                            pass
        finally:
            try:
                messages.put_nowait(None)
            except queue.Full:
                pass

    # With -loglevel error, even a successful exit can hide decoder failures.
    # Drain bounded chunks to avoid blocking FFmpeg. Keep only the public code.
    error_code = None

    def read_diagnostics() -> None:
        nonlocal error_code
        tail = ""
        try:
            while chunk := process.stderr.read(4096):
                message = tail + chunk.lower()
                if "no space left on device" in message or "disk quota exceeded" in message:
                    error_code = "insufficient_storage"
                elif "cannot allocate memory" in message or "out of memory" in message:
                    error_code = "insufficient_memory"
                elif error_code is None and chunk.strip():
                    error_code = "ffmpeg_failed"
                tail = message[-32:]
        except (OSError, ValueError):
            error_code = "ffmpeg_failed"

    diagnostics = threading.Thread(target=read_diagnostics, name="batchconv-ffmpeg-errors", daemon=True)
    diagnostics.start()
    reader = threading.Thread(target=read_progress, name="batchconv-ffmpeg-progress", daemon=True)
    reader.start()
    progress_values: dict[str, str] = {}
    try:
        process_callback(process)
        while True:
            now = time.monotonic()
            if pause_event.is_set():
                if pause_started is None:
                    pause_started = now
            elif pause_started is not None:
                paused_total += max(0.0, now - pause_started)
                pause_started = None

            active_elapsed = max(
                0.0,
                now - started - paused_total - (now - pause_started if pause_started is not None else 0.0),
            )
            if cancel_event.is_set():
                _terminate_process(process, grace_seconds=4)
                raise InterruptedError("cancelled")
            if active_elapsed > timeout_seconds:
                _terminate_process(process, grace_seconds=4)
                raise TimeoutError("conversion_timeout")
            if (
                max_output_bytes is not None
                and destination.exists()
                and destination.stat().st_size > max_output_bytes
            ):
                _terminate_process(process, grace_seconds=4)
                raise ValueError("output_too_large")

            if process.poll() is not None and messages.empty():
                break
            try:
                line = messages.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                if process.poll() is not None:
                    break
                continue
            parsed = parse_ffmpeg_progress_line(line)
            if not parsed:
                continue
            key, value = parsed
            progress_values[key] = value
            if key == "progress":
                out_time_us = progress_values.get("out_time_us")
                if out_time_us and duration_seconds and duration_seconds > 0:
                    try:
                        media_seconds = max(0.0, int(out_time_us) / 1_000_000)
                        ratio = min(99.5, max(0.0, media_seconds / duration_seconds * 100))
                        eta = max(0.0, active_elapsed / max(ratio / 100, 0.001) - active_elapsed)
                        scaled = min(99.5, max(0.0, progress_offset + ratio * progress_scale))
                        progress_callback(scaled, active_elapsed, eta)
                    except (TypeError, ValueError, OverflowError):
                        progress_callback(None, active_elapsed, None)
                else:
                    progress_callback(None, active_elapsed, None)
                if value == "end":
                    break

        return_code = process.wait(timeout=5)
        if cancel_event.is_set():
            raise InterruptedError("cancelled")
        diagnostics.join(timeout=2)
        if return_code != 0 or error_code or diagnostics.is_alive():
            raise RuntimeError(error_code or "ffmpeg_failed")
    finally:
        if process.poll() is None:
            _terminate_process(process, grace_seconds=3)
        reader.join(timeout=1)
        diagnostics.join(timeout=1)
        if process.stdout:
            process.stdout.close()
        if process.stderr:
            process.stderr.close()


def _terminate_process(process: subprocess.Popen, grace_seconds: float = 3.0) -> None:
    if process.poll() is not None:
        return
    try:
        process.terminate()
    except (OSError, ProcessLookupError):
        return
    try:
        process.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
        except (OSError, ProcessLookupError):
            pass
        try:
            process.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            pass


def verify_media_output(
    executable: str, output: Path, timeout_seconds: int = 180, process_callback=None, cancel_event=None
) -> None:
    if not output.is_file() or output.stat().st_size <= 0:
        raise RuntimeError("empty_output")
    command = [
        executable,
        "-v",
        "error",
        "-nostdin",
        "-xerror",
        "-err_detect",
        "crccheck+explode",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(output),
        "-map",
        "0:v?",
        "-map",
        "0:a?",
        # A frame-rate time base can round distinct MKV timestamps to the same
        # tick in the null muxer. Preserve timing during the verification pass.
        "-fps_mode:v",
        "passthrough",
        "-enc_time_base:v",
        "1:1000000",
        "-f",
        "null",
        "-",
    ]
    with subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
    ) as proc:
        # FFmpeg 6.1 can log a FLAC decoder error and still return 0 with -xerror.
        # Drain error-level output concurrently without retaining filenames or filling a pipe.
        decoder_error = threading.Event()

        def read_errors():
            try:
                while chunk := proc.stderr.read(65536):
                    if chunk.strip():
                        decoder_error.set()
            except (OSError, ValueError):
                decoder_error.set()

        reader = threading.Thread(target=read_errors, name="batchconv-verify", daemon=True)
        reader.start()
        try:
            if process_callback:
                process_callback(proc)
            return_code = proc.wait(timeout=timeout_seconds)
        finally:
            _terminate_process(proc)
            reader.join(timeout=1)
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("cancelled")
        if return_code or decoder_error.is_set() or reader.is_alive():
            raise RuntimeError("output_verification_failed")


def verify_image_output(output: Path, expected_format: str, size=None) -> None:
    if not output.is_file() or output.stat().st_size <= 0:
        raise RuntimeError("empty_output")
    with Image.open(output, formats=(expected_format,)) as image:
        image.verify()
    with Image.open(output, formats=(expected_format,)) as image:
        image.load()
        if image.format != expected_format or (size and image.size != size):
            raise RuntimeError("output_format_mismatch")

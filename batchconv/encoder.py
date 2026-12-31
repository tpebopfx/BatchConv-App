from __future__ import annotations

import json
import math
import re
import struct
import subprocess
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

from .formats import FormatProfile, FormatRegistry, engine_path

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".m4v",
    ".mkv",
    ".webm",
    ".avi",
    ".mpg",
    ".mpeg",
    ".ts",
    ".m2ts",
}
QUALITY_CRF = {"maximum": 18, "high": 20, "balanced": 23, "smaller": 27}
SPEED_PRESETS = {"fastest": "veryfast", "balanced": "medium", "smaller_file": "slow"}
AUDIO_BITRATES = {96_000, 128_000, 160_000, 192_000, 256_000}
RESOLUTION_PRESETS = {"source", "2160p", "1440p", "1080p", "720p", "480p", "360p"}


class EncoderError(ValueError):
    def __init__(self, code: str, detail: str | None = None):
        super().__init__(code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class TargetBitrate:
    total_bps: int
    video_bps: int
    audio_bps: int
    overhead_fraction: float


def _fraction(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A", "0:0"}:
        return None
    try:
        parsed = Fraction(value.replace(":", "/"))
        return float(parsed) if parsed.denominator else None
    except (ValueError, ZeroDivisionError):
        return None


def fit_even_dimensions(
    width: int,
    height: int,
    max_width: int,
    max_height: int,
    *,
    allow_upscale: bool = False,
    aspect: Fraction | None = None,
) -> tuple[int, int]:
    """Fit yuv420p inside both bounds, keeping the original display aspect ratio."""
    if min(width, height, max_width, max_height) < 2:
        raise EncoderError("invalid_dimensions")
    if not allow_upscale:
        max_width, max_height = min(width, max_width), min(height, max_height)
    # Round the bounds down first. Rounding the scaled output up can enlarge an odd source.
    x, y = max_width // 2 * 2, max_height // 2 * 2
    dar = aspect if aspect is not None else Fraction(width, height)
    if dar <= 0:
        raise EncoderError("invalid_dimensions")
    portrait = dar < 1
    if portrait:
        x, y, dar = y, x, 1 / dar

    # x is the long side. A one-pixel rounding error is at most 0.5% at 200 px.
    # Below that, anchor on the short side and refit the long side for thin frames.
    if x >= y * dar:
        x = round(y * dar / 2) * 2
    else:
        ideal = x / dar
        y = max(2, round(ideal / 2) * 2)
        if y * dar > x * Fraction(201, 200) and y * dar - x > 1:
            y -= 2
            if y < 2:
                raise EncoderError("invalid_dimensions")
        if y < 200:
            x = min(x, round(y * dar / 2) * 2)
    return (y, x) if portrait else (x, y)


def _display_aspect(video: dict) -> Fraction | None:
    """Use original pixel aspect before rounding display dimensions to whole pixels."""
    sar = video.get("sample_aspect_ratio")
    if not sar or sar in {"1:1", "unknown", "N/A", "0:1", "0:0"}:
        return None
    if not video.get("width") or not video.get("height"):
        return None
    try:
        ratio = Fraction(str(sar).replace(":", "/")) * video["width"] / video["height"]
    except (ValueError, ZeroDivisionError):
        return None
    if ratio <= 0:
        return None
    return 1 / ratio if video.get("rotation") in (90, 270) else ratio


def resolution_box(preset: str, width: int, height: int) -> tuple[int, int] | None:
    if preset == "source":
        return None
    boxes = {
        "2160p": (3840, 2160),
        "1440p": (2560, 1440),
        "1080p": (1920, 1080),
        "720p": (1280, 720),
        "480p": (854, 480),
        "360p": (640, 360),
    }
    if preset not in boxes:
        raise EncoderError("invalid_resolution")
    box_w, box_h = boxes[preset]
    if height > width:
        return box_h, box_w
    if width == height:
        side = min(box_w, box_h)
        return side, side
    return box_w, box_h


def output_dimensions(
    preset: str, width: int, height: int, *, aspect: Fraction | None = None
) -> tuple[int, int]:
    """One geometry calculation for the UI preview, local plan and Colab."""
    box = resolution_box(preset, width, height) or (width, height)
    return fit_even_dimensions(width, height, *box, aspect=aspect)


def resolution_choices(analysis: dict | None) -> dict[str, tuple[int, int]]:
    video = (analysis or {}).get("video") or {}
    width = video.get("display_width") or video.get("width")
    height = video.get("display_height") or video.get("height")
    if not width or not height or min(width, height) < 2:
        return {}
    choices = {}
    aspect = _display_aspect(video)
    for preset in ("source", "1080p", "720p", "480p", "360p"):
        try:
            size = output_dimensions(preset, width, height, aspect=aspect)
        except EncoderError as exc:
            if exc.code != "invalid_dimensions" or preset == "source":
                raise
            continue
        if size not in choices.values() and size[0] <= width and size[1] <= height:
            choices[preset] = size
    return choices


def calculate_target_bitrate(
    target_size_bytes: int,
    duration_seconds: float,
    audio_bitrate_bps: int,
    overhead_fraction: float = 0.015,
) -> TargetBitrate:
    if (
        type(target_size_bytes) is not int
        or type(duration_seconds) not in (int, float)
        or target_size_bytes <= 0
        or not math.isfinite(duration_seconds)
        or duration_seconds <= 0
    ):
        raise EncoderError("invalid_target_size")
    if audio_bitrate_bps < 0 or not 0 <= overhead_fraction < 0.25:
        raise EncoderError("invalid_bitrate_options")
    total_bps = int(target_size_bytes * 8 / duration_seconds)
    usable_bps = int(total_bps * (1.0 - overhead_fraction))
    video_bps = usable_bps - audio_bitrate_bps
    if video_bps < 100000:
        raise EncoderError("target_size_impossible_audio_budget")
    return TargetBitrate(total_bps, video_bps, audio_bitrate_bps, overhead_fraction)


def _safe_float(value: Any, *, signed=False) -> float | None:
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) and (signed or parsed >= 0) else None
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any) -> int | None:
    try:
        parsed = int(value)
        return parsed if parsed >= 0 else None
    except (TypeError, ValueError):
        return None


def _rate(value: Any) -> Fraction | None:
    """Read positive rational metadata without passing through binary floating point."""
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,10}(?:[/:.][0-9]{1,10})?", text):
        return None
    try:
        rate = Fraction(text.replace(":", "/"))
    except ZeroDivisionError:
        return None
    return rate if rate > 0 else None


def main_video_stream(streams: list[dict]) -> dict:
    """Match the first non-artwork video used for FFmpeg's 0:V:0 mapping."""
    return next(
        (
            s
            for s in streams
            if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")
        ),
        {},
    )


def frame_rates(stream: dict) -> dict:
    """Keep average and nominal rates distinct. Their difference alone does not prove VFR."""
    avg = _rate(stream.get("avg_frame_rate"))
    nominal = _rate(stream.get("r_frame_rate"))
    return {
        "avg_frame_rate": f"{avg.numerator}/{avg.denominator}" if avg else None,
        "r_frame_rate": f"{nominal.numerator}/{nominal.denominator}" if nominal else None,
        "frame_rate_estimated": bool(stream.get("frame_rate_estimated")),
    }


def mpeg4_timing(video: dict) -> list[str]:
    """MPEG-4 Part 2 cannot encode a time-base denominator above 65535."""
    base = _rate(video.get("time_base"))
    if base and base.denominator <= 65535:
        return ["-enc_time_base:v", "demux"]
    rates = frame_rates(video)
    if not rates["avg_frame_rate"] or rates["avg_frame_rate"] != rates["r_frame_rate"]:
        # A fine supported tick avoids snapping irregular times to a nominal frame grid.
        return ["-enc_time_base:v", "1:60000"]
    if base and base.numerator == 1 and base.denominator <= 2**31 - 1:
        # The encoder can approximate a constant interval. Store it in the original MP4 ticks.
        return ["-video_track_timescale", str(base.denominator)]
    return []


def _android_frame_rate(fmt) -> str | None:
    # Android KEY_FRAME_RATE can be Float or Integer. Preserve the shortest decimal
    # that round-trips through the original 32-bit float, without JNI widening noise.
    try:
        value = fmt.getFloat("frame-rate")
        if not math.isfinite(value) or value <= 0:
            return None
        packed = struct.pack("!f", value)
        for digits in range(1, 10):
            text = format(value, f".{digits}g")
            if struct.pack("!f", float(text)) == packed:
                return format(Decimal(text), "f")
    except Exception:
        return str(fmt.getInteger("frame-rate"))
    return None


def _normalize_stream(stream: dict[str, Any]) -> dict[str, Any]:
    tags = stream.get("tags") or {}
    side_data = stream.get("side_data_list") or []
    rotation = _safe_float(tags.get("rotate"), signed=True)
    if rotation is None:
        for item in side_data:
            candidate = _safe_float(item.get("rotation"), signed=True)
            if candidate is not None:
                rotation = candidate
                break
    rotation = int(round(rotation or 0)) % 360
    width = _safe_int(stream.get("width"))
    height = _safe_int(stream.get("height"))
    if width and height and rotation in {90, 270}:
        display_width, display_height = height, width
    else:
        display_width, display_height = width, height
    sar = _fraction(stream.get("sample_aspect_ratio")) or 1
    if not 1 / 100 <= sar <= 100:
        raise EncoderError("invalid_dimensions")
    if width and height and sar != 1:
        # Preserve the displayed ratio while never increasing either physical dimension.
        display_width, display_height = round(width * min(1, sar)), round(height / max(1, sar))
        if rotation in {90, 270}:
            display_width, display_height = display_height, display_width
    pixel_format = str(stream.get("pix_fmt") or "unknown")
    bits = _safe_int(stream.get("bits_per_raw_sample"))
    if bits is None:
        bit_match = re.search(r"p(9|10|12|14|16)(?:le|be)?$", pixel_format)
        bits = int(bit_match.group(1)) if bit_match else (8 if pixel_format != "unknown" else None)
    rates = frame_rates(stream)
    avg_fps = _fraction(rates["avg_frame_rate"])
    real_fps = _fraction(rates["r_frame_rate"])
    fps = avg_fps or real_fps
    color_transfer = str(stream.get("color_transfer") or "unknown")
    color_primaries = str(stream.get("color_primaries") or "unknown")
    is_hdr = color_transfer in {"smpte2084", "arib-std-b67"}
    return {
        "index": _safe_int(stream.get("index")),
        "codec": str(stream.get("codec_name") or "unknown"),
        "codec_long_name": str(stream.get("codec_long_name") or "unknown"),
        "profile": str(stream.get("profile") or "unknown"),
        "level": _safe_int(stream.get("level")),
        "width": width,
        "height": height,
        "display_width": display_width,
        "display_height": display_height,
        "rotation": rotation,
        **rates,
        "time_base": stream.get("time_base"),
        "color_range": stream.get("color_range"),
        "field_order": stream.get("field_order"),
        "fps": fps,
        "avg_fps": avg_fps,
        "pixel_format": pixel_format,
        "bit_depth": bits,
        "sample_aspect_ratio": str(stream.get("sample_aspect_ratio") or "unknown"),
        "display_aspect_ratio": str(stream.get("display_aspect_ratio") or "unknown"),
        "bitrate_bps": _safe_int(stream.get("bit_rate")),
        "color_primaries": color_primaries,
        "color_transfer": color_transfer,
        "color_space": str(stream.get("color_space") or "unknown"),
        "is_hdr": bool(is_hdr),
        "wide_gamut": color_primaries == "bt2020",
        "language": str(tags.get("language") or "und"),
    }


def _probe_with_ffprobe(path: Path, ffprobe: str) -> dict[str, Any]:
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-protocol_whitelist",
                "file,pipe",
                "-v",
                "error",
                "-show_format",
                "-show_streams",
                "-show_chapters",
                "-of",
                "json",
                str(path),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise EncoderError("analysis_failed") from exc
    if result.returncode != 0:
        raise EncoderError("invalid_media_file")
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise EncoderError("analysis_failed") from exc
    if not isinstance(payload, dict):
        raise EncoderError("analysis_failed")
    return payload


def _probe_with_android(path: Path) -> dict[str, Any] | None:
    """Best-effort Android MediaExtractor fallback when ffprobe is not packaged."""
    extractor = None
    try:
        from jnius import autoclass  # type: ignore[import-not-found]

        MediaExtractor = autoclass("android.media.MediaExtractor")
        extractor = MediaExtractor()
        extractor.setDataSource(str(path))
        streams: list[dict[str, Any]] = []
        for index in range(int(extractor.getTrackCount())):
            fmt = extractor.getTrackFormat(index)
            item: dict[str, Any] = {"index": index}
            for key in (
                "mime",
                "width",
                "height",
                "frame-rate",
                "durationUs",
                "bitrate",
                "profile",
                "level",
                "sample-rate",
                "channel-count",
                "color-standard",
                "color-transfer",
                "color-range",
            ):
                try:
                    if fmt.containsKey(key):
                        if key == "frame-rate":
                            item[key] = _android_frame_rate(fmt)
                            continue
                        value = fmt.getString(key) if key == "mime" else fmt.getInteger(key)
                        item[key] = value
                except Exception:
                    try:
                        item[key] = fmt.getLong(key)
                    except Exception:
                        pass
            mime = str(item.get("mime", ""))
            if mime.startswith("video/"):
                # MediaFormat COLOR_TRANSFER constants: SDR video=3,
                # ST2084/PQ=6, HLG=7. Unknown values stay unknown rather
                # than being guessed as HDR.
                transfer_codes = {3: "bt709", 6: "smpte2084", 7: "arib-std-b67"}
                standard_codes = {1: "bt709", 2: "bt601", 4: "bt601", 6: "bt2020"}
                transfer = transfer_codes.get(item.get("color-transfer"), "unknown")
                primaries = standard_codes.get(item.get("color-standard"), "unknown")
                streams.append(
                    {
                        "index": index,
                        "codec_type": "video",
                        "codec_name": mime.split("/", 1)[1],
                        "width": item.get("width"),
                        "height": item.get("height"),
                        "r_frame_rate": item.get("frame-rate"),
                        "frame_rate_estimated": True,
                        "bit_rate": item.get("bitrate"),
                        "profile": item.get("profile"),
                        "level": item.get("level"),
                        "pix_fmt": "unknown",
                        "durationUs": item.get("durationUs"),
                        "color_transfer": transfer,
                        "color_primaries": primaries,
                        "color_space": "bt2020nc" if primaries == "bt2020" else "unknown",
                    }
                )
            elif mime.startswith("audio/"):
                streams.append(
                    {
                        "index": index,
                        "codec_type": "audio",
                        "codec_name": mime.split("/", 1)[1],
                        "sample_rate": item.get("sample-rate"),
                        "channels": item.get("channel-count"),
                        "bit_rate": item.get("bitrate"),
                        "durationUs": item.get("durationUs"),
                    }
                )
        if not streams:
            return None
        durations = [item.get("durationUs") for item in streams if item.get("durationUs")]
        duration_us = max((int(value) for value in durations), default=None)
        duration_seconds = duration_us / 1_000_000 if duration_us else None
        return {
            "format": {
                "format_name": "android_media_extractor",
                "duration": duration_seconds,
                "size": path.stat().st_size,
            },
            "streams": streams,
            "chapters": [],
        }
    except Exception:
        return None
    finally:
        if extractor is not None:
            try:
                extractor.release()
            except Exception:
                pass


def _probe_with_ffmpeg_text(path: Path, ffmpeg: str) -> dict[str, Any] | None:
    try:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-nostdin", "-protocol_whitelist", "file,pipe", "-i", str(path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    text = result.stderr or ""
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    duration = None
    if duration_match:
        h, m, s = duration_match.groups()
        duration = int(h) * 3600 + int(m) * 60 + float(s)
    stream_lines = [line for line in text.splitlines() if "Stream #" in line]
    streams: list[dict[str, Any]] = []
    for index, line in enumerate(stream_lines):
        video = re.search(r"Video:\s*([^,]+),.*?(\d{2,5})x(\d{2,5})", line)
        fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", line)
        audio = re.search(r"Audio:\s*([^,]+)", line)
        if video:
            streams.append(
                {
                    "index": index,
                    "codec_type": "video",
                    "codec_name": video.group(1).strip(),
                    "width": int(video.group(2)),
                    "height": int(video.group(3)),
                    "avg_frame_rate": fps.group(1) if fps else None,
                    "frame_rate_estimated": True,
                    "pix_fmt": "unknown",
                }
            )
        elif audio:
            streams.append({"index": index, "codec_type": "audio", "codec_name": audio.group(1).strip()})
    if not streams:
        return None
    return {
        "format": {"format_name": "unknown", "duration": duration, "size": path.stat().st_size},
        "streams": streams,
        "chapters": [],
    }


def analyze_video(path: Path, display_name: str, ffmpeg_path: str | None = None) -> dict[str, Any]:
    path = path.resolve()
    if not path.is_file() or path.stat().st_size <= 0:
        raise EncoderError("invalid_media_file")
    extension = Path(display_name).suffix.lower()
    if extension not in VIDEO_EXTENSIONS:
        raise EncoderError("unsupported_video_format")
    ffprobe = engine_path("ffprobe")
    payload = _probe_with_ffprobe(path, ffprobe) if ffprobe else None
    analysis_source = "ffprobe" if payload is not None else None
    if payload is None:
        payload = _probe_with_android(path)
        if payload is not None:
            analysis_source = "android_media_extractor"
    if payload is None and ffmpeg_path:
        payload = _probe_with_ffmpeg_text(path, ffmpeg_path)
        if payload is not None:
            analysis_source = "ffmpeg_text_fallback"
    if payload is None:
        raise EncoderError("analysis_unavailable")

    streams = payload.get("streams") if isinstance(payload.get("streams"), list) else []
    selected = main_video_stream(streams)
    audio_streams = [item for item in streams if item.get("codec_type") == "audio"]
    subtitle_streams = [item for item in streams if item.get("codec_type") == "subtitle"]
    if not selected:
        raise EncoderError("no_video_stream")
    video = _normalize_stream(selected)
    if not video.get("width") or not video.get("height"):
        raise EncoderError("video_dimensions_unknown")
    if min(video["display_width"], video["display_height"]) < 2:
        raise EncoderError("invalid_dimensions")
    fmt = payload.get("format") if isinstance(payload.get("format"), dict) else {}
    duration = _safe_float(fmt.get("duration"))
    if not duration:
        duration = _safe_float(payload.get("duration"))
    if duration is None:
        # Android MediaExtractor may report duration per-track; try it without assuming a value.
        duration_us = None
        for stream in streams:
            duration_us = duration_us or _safe_int(stream.get("durationUs"))
        duration = duration_us / 1_000_000 if duration_us else None
    audio = []
    for stream in audio_streams:
        tags = stream.get("tags") or {}
        audio.append(
            {
                "index": _safe_int(stream.get("index")),
                "codec": str(stream.get("codec_name") or "unknown"),
                "language": str(tags.get("language") or "und"),
                "channels": _safe_int(stream.get("channels")),
                "sample_fmt": stream.get("sample_fmt"),
                "layout": stream.get("channel_layout"),
                "sample_rate": _safe_int(stream.get("sample_rate")),
                "bitrate_bps": _safe_int(stream.get("bit_rate")),
            }
        )
    size_bytes = _safe_int(fmt.get("size")) or path.stat().st_size
    duration_value = round(duration, 3) if duration else None
    warnings: list[str] = []
    if video.get("is_hdr"):
        warnings.append("hdr_source_requires_explicit_output_policy")
    elif video.get("wide_gamut"):
        warnings.append("wide_gamut_source_detected_hdr_transfer_not_confirmed")
    if (video.get("bit_depth") or 8) > 8 and not video.get("is_hdr"):
        warnings.append("source_bit_depth_will_be_reduced_by_default_8bit_profile")
    if len(audio_streams) > 1:
        warnings.append("multiple_audio_tracks_only_first_track_used_by_default_profile")
    if duration_value is None:
        warnings.append("duration_unknown_target_size_unavailable")
    if subtitle_streams:
        warnings.append("subtitle_tracks_require_explicit_handling")
    return {
        "name": display_name,
        "size_bytes": size_bytes,
        "duration_seconds": duration_value,
        "container": str(fmt.get("format_name") or "unknown"),
        "overall_bitrate_bps": _safe_int(fmt.get("bit_rate")),
        "video": video,
        "audio": audio,
        "subtitle_count": len(subtitle_streams),
        "subtitles": [x.get("codec_name") for x in subtitle_streams],
        "chapter_count": len(payload.get("chapters") or []),
        "is_hdr": bool(video.get("is_hdr")),
        "analysis_source": analysis_source or "unknown",
        "warnings": warnings,
    }


def validate_encoder_options(job_type: str, options: dict[str, Any]) -> dict[str, Any]:
    """Validate portable Encoder settings without requiring a local FFmpeg build."""
    if job_type not in {
        "encoder_compatibility",
        "encoder_compress_quality",
        "encoder_compress_target",
        "encoder_lossless",
        "encoder_remux",
    }:
        raise EncoderError("invalid_encoder_job_type")
    if not isinstance(options, dict):
        raise EncoderError("invalid_encoder_options")
    allowed = {
        "resolution",
        "fps",
        "quality_preset",
        "speed_preset",
        "audio_bitrate",
        "target_size_bytes",
        "hdr_to_sdr",
        "preserve_metadata",
    }
    if set(options) - allowed:
        raise EncoderError("invalid_encoder_options")
    if any(type(v) not in (str, int, bool) for v in options.values()):
        raise EncoderError("invalid_encoder_options")
    normalized = dict(options)
    normalized.setdefault("resolution", "1080p" if job_type == "encoder_compatibility" else "source")
    normalized.setdefault("fps", "source")
    normalized.setdefault("audio_bitrate", 160_000)
    normalized.setdefault("quality_preset", "high")
    normalized.setdefault("speed_preset", "balanced")
    normalized.setdefault("hdr_to_sdr", False)
    normalized.setdefault("preserve_metadata", True)
    if not isinstance(normalized["preserve_metadata"], bool):
        raise EncoderError("invalid_encoder_options")
    if normalized["resolution"] not in RESOLUTION_PRESETS:
        raise EncoderError("invalid_resolution")
    if normalized["fps"] not in {"source", 24, 25, 30, 50, 60}:
        raise EncoderError("invalid_fps")
    if normalized["audio_bitrate"] not in AUDIO_BITRATES:
        raise EncoderError("invalid_audio_bitrate")
    if normalized["quality_preset"] not in QUALITY_CRF:
        raise EncoderError("invalid_quality_preset")
    if normalized["speed_preset"] not in SPEED_PRESETS:
        raise EncoderError("invalid_speed_preset")
    if not isinstance(normalized["hdr_to_sdr"], bool):
        raise EncoderError("invalid_encoder_options")
    if job_type == "encoder_compress_target":
        target = normalized.get("target_size_bytes")
        if (
            not isinstance(target, int)
            or isinstance(target, bool)
            or not 1_000_000 <= target <= 1_073_741_824
        ):
            raise EncoderError("invalid_target_size")
    elif "target_size_bytes" in normalized:
        raise EncoderError("invalid_encoder_options")
    return normalized


def build_colab_manifest(
    source_name: str, source_size: int, job_type: str, options: dict[str, Any], source_sha256: str
) -> dict[str, Any]:
    """Create a portable Colab handoff. It contains no local paths, tokens, or argv."""
    normalized = validate_encoder_options(job_type, options)
    name = Path(source_name).name[:180]
    if not name or Path(name).suffix.lower() not in VIDEO_EXTENSIONS or source_size <= 0:
        raise EncoderError("invalid_media_file")
    if not isinstance(source_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise EncoderError("invalid_manifest")
    extension = "mkv" if job_type in {"encoder_lossless", "encoder_remux"} else "mp4"
    quality_mode = {
        "encoder_compatibility": "compatibility_transcode_lossy",
        "encoder_compress_quality": "near_lossless_quality_based_lossy",
        "encoder_compress_target": "target_size_two_pass_lossy",
        "encoder_lossless": "strict_lossless_ffv1_flac",
        "encoder_remux": "stream_copy_remux_no_reencode",
    }[job_type]
    return {
        "schema_version": 1,
        "created_by": "BatchConv",
        "provider": "colab_notebook_manual_handoff",
        "source": {"name": name, "size_bytes": int(source_size), "sha256": source_sha256},
        "job": {"type": job_type, "output_extension": extension},
        "options": normalized,
        "plan": {
            "quality_mode": quality_mode,
            "lossless": job_type in {"encoder_lossless", "encoder_remux"},
            "warnings": [
                "Colab will independently probe the uploaded source before encoding.",
                "A target size is an estimate; the notebook will report actual output size.",
            ],
        },
        "notebook_url": "https://colab.research.google.com/#create=true",
    }


def detect_encoder_filters(executable: str | None) -> set[str]:
    if not executable:
        return set()
    try:
        result = subprocess.run(
            [executable, "-hide_banner", "-filters"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=12,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    found = set()
    for line in (result.stdout or "").splitlines():
        match = re.match(r"\s*[TSC\.]{3}\s+([A-Za-z0-9_]+)\s+", line)
        if match:
            found.add(match.group(1))
    return found


def encoder_capabilities(registry: FormatRegistry) -> dict[str, Any]:
    filters = detect_encoder_filters(registry.ffmpeg_path)
    ffprobe_available = bool(engine_path("ffprobe"))
    profiles = []
    if registry.ffmpeg_path and "mp4" in registry.muxers and {"libx264", "aac"}.issubset(registry.encoders):
        profiles.extend(
            [
                {
                    "id": "mobile_1080p_h264_aac",
                    "label": "Mobile compatibility · 1080p H.264/AAC",
                    "mode": "compatibility",
                },
                {
                    "id": "mobile_720p_h264_aac",
                    "label": "Mobile compatibility · 720p H.264/AAC",
                    "mode": "compatibility",
                },
                {
                    "id": "keep_resolution_h264_aac",
                    "label": "Keep resolution · H.264/AAC",
                    "mode": "compatibility",
                },
                {
                    "id": "compress_h264_quality",
                    "label": "H.264 · Quality-based compression",
                    "mode": "quality",
                },
                {
                    "id": "compress_h264_target",
                    "label": "H.264 · Target-size two-pass",
                    "mode": "target_size",
                },
            ]
        )
    elif registry.ffmpeg_path and "mp4" in registry.muxers and {"mpeg4", "aac"}.issubset(registry.encoders):
        profiles.extend(
            [
                {
                    "id": "mobile_720p_mpeg4_aac",
                    "label": "Compatibility · 720p MPEG-4/AAC (legacy devices only)",
                    "mode": "compatibility_limited",
                },
                {
                    "id": "compress_mpeg4_quality",
                    "label": "MPEG-4 · Quality-based compression (limited compatibility)",
                    "mode": "quality_limited",
                },
                {
                    "id": "compress_mpeg4_target",
                    "label": "MPEG-4 · Target-size two-pass",
                    "mode": "target_size_limited",
                },
            ]
        )
    if registry.ffmpeg_path and "matroska" in registry.muxers:
        profiles.append(
            {"id": "remux_mkv_stream_copy", "label": "Remux to MKV · no re-encoding", "mode": "remux"}
        )
        if {"ffv1", "flac"}.issubset(registry.encoders):
            profiles.append(
                {"id": "strict_lossless_ffv1", "label": "Strict lossless · FFV1/FLAC MKV", "mode": "lossless"}
            )
    version = None
    if registry.ffmpeg_path:
        try:
            result = subprocess.run(
                [registry.ffmpeg_path, "-version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=5,
                check=False,
            )
            version = (result.stdout or "").splitlines()[0][:160]
        except (OSError, subprocess.SubprocessError):
            pass
    return {
        "local_available": bool(registry.ffmpeg_path),
        "ffmpeg_version": version,
        "ffprobe_available": ffprobe_available,
        "video_encoders": sorted(
            registry.encoders.intersection(
                {
                    "libx264",
                    "h264_mediacodec",
                    "mpeg4",
                    "libx265",
                    "hevc_mediacodec",
                    "libvpx-vp9",
                    "av1",
                    "librav1e",
                    "ffv1",
                }
            )
        ),
        "audio_encoders": sorted(registry.encoders.intersection({"aac", "libopus", "flac", "libmp3lame"})),
        "filters": sorted(filters.intersection({"scale", "zscale", "tonemap", "fps", "setsar", "format"})),
        "profiles": profiles,
        "hardware_acceleration": {
            "android_mediacodec": "not_integrated_in_this_build",
            "software_ffmpeg": bool(registry.ffmpeg_path),
        },
        "cloud_providers": {
            "local": {"available": bool(registry.ffmpeg_path)},
            "colab_notebook": {
                "available": True,
                "mode": "manual_handoff",
                "notebook_url": "https://colab.research.google.com/#create=true",
            },
            "colab_enterprise": {
                "available": False,
                "reason": "requires_trusted_backend_and_google_cloud_project",
            },
            "remote_worker": {"available": False, "reason": "requires_user_configured_https_worker"},
        },
    }


def _encoder_name(registry: FormatRegistry) -> str:
    if "libx264" in registry.encoders:
        return "libx264"
    if "mpeg4" in registry.encoders:
        return "mpeg4"
    raise EncoderError("h264_encoder_unavailable")


def build_encoder_profile(
    registry: FormatRegistry,
    analysis: dict[str, Any],
    job_type: str,
    options: dict[str, Any],
) -> tuple[FormatProfile, dict[str, Any]]:
    """Build a closed, validated FFmpeg profile; never accepts raw FFmpeg arguments."""
    if not isinstance(options, dict):
        raise EncoderError("invalid_encoder_options")
    allowed_job_types = {
        "encoder_compatibility",
        "encoder_compress_quality",
        "encoder_compress_target",
        "encoder_lossless",
        "encoder_remux",
        "encoder_advanced",
    }
    if job_type not in allowed_job_types:
        raise EncoderError("invalid_encoder_job_type")
    options = validate_encoder_options(job_type, options)
    if not registry.ffmpeg_path and not registry.encoders:
        raise EncoderError("ffmpeg_unavailable")
    video = analysis.get("video") or {}
    width, height = (
        video.get("display_width") or video.get("width"),
        video.get("display_height") or video.get("height"),
    )
    if not width or not height or video.get("rotation", 0) not in (0, 90, 180, 270):
        raise EncoderError("video_dimensions_unknown")
    if min(width, height) < 2:
        raise EncoderError("invalid_dimensions")
    extension = Path(str(analysis.get("name") or "video.mp4")).suffix.lower()
    if extension not in VIDEO_EXTENSIONS:
        raise EncoderError("unsupported_video_format")
    muxers = registry.muxers
    encoders = registry.encoders
    fps_policy = options.get("fps", "source")
    if fps_policy not in {"source", 24, 25, 30, 50, 60}:
        raise EncoderError("invalid_fps")
    fps_filter = [] if fps_policy == "source" else ["fps=fps=" + str(int(fps_policy))]
    metadata_args = (
        ["-map_metadata", "0", "-map_chapters", "0"]
        if options.get("preserve_metadata", True)
        else ["-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1"]
    )
    metadata = {
        "job_type": job_type,
        "provider": "local",
        "source_analysis": analysis,
        "preserve_metadata": options["preserve_metadata"],
        "options": {},
        "quality_mode": "compatibility_transcode",
        "lossless": False,
        "warnings": [],
    }

    video_map = f"0:{video['index']}" if video.get("index") is not None else "0:V:0"
    if job_type == "encoder_remux":
        if "matroska" not in muxers:
            raise EncoderError("muxer_unavailable")
        profile = FormatProfile(
            "encoder_remux_mkv",
            "video",
            "MKV stream copy",
            "mkv",
            "video/x-matroska",
            (extension,),
            "ffmpeg",
            ffmpeg_args=("-map", video_map, "-map", "0:a?", "-map", "0:s?", *metadata_args, "-c", "copy"),
            muxer="matroska",
        )
        metadata["quality_mode"] = "remux_stream_copy"
        metadata["lossless"] = False
        metadata["options"] = {"container": "mkv", "video_codec": "copy", "audio_codec": "copy"}
        return profile, metadata

    if job_type == "encoder_lossless":
        if not {"ffv1", "flac"}.issubset(encoders) or "matroska" not in muxers:
            raise EncoderError("lossless_profile_unavailable")
        if (
            video.get("rotation")
            or analysis.get("subtitle_count")
            or any(
                track.get("sample_fmt") not in (None, "s16", "s16p", "s32", "s32p")
                for track in analysis.get("audio", [])
            )
        ):
            raise EncoderError("lossless_profile_unavailable")
        pixel_format = str(video.get("pixel_format") or "")
        if not pixel_format or pixel_format == "unknown":
            raise EncoderError("lossless_profile_unavailable")
        args = [
            "-map",
            video_map,
            "-map",
            "0:a?",
            *metadata_args,
            "-fps_mode",
            "passthrough",
            "-enc_time_base:v",
            "demux",
            "-c:v",
            "ffv1",
            "-level",
            "3",
            "-c:a",
            "flac",
        ]
        if pixel_format and pixel_format != "unknown":
            args += ["-pix_fmt", pixel_format]
        profile = FormatProfile(
            "encoder_lossless_ffv1",
            "video",
            "FFV1 / FLAC strict lossless",
            "mkv",
            "video/x-matroska",
            (extension,),
            "ffmpeg",
            ffmpeg_args=tuple(args),
            muxer="matroska",
            required_encoders=("ffv1", "flac"),
            required_muxers=("matroska",),
        )
        metadata["quality_mode"] = "strict_lossless_decoded_essence"
        metadata["lossless"] = True
        metadata["warnings"] = ["Lossless output may be larger than the original."]
        metadata["options"] = {
            "video_encoder": "ffv1",
            "audio_encoder": "flac",
            "pixel_format": pixel_format or "decoder_default",
        }
        return profile, metadata

    if "mp4" not in muxers:
        raise EncoderError("muxer_unavailable")
    encoder = _encoder_name(registry)
    audio_encoder = "aac" if "aac" in encoders else None
    if audio_encoder is None:
        raise EncoderError("audio_encoder_unavailable")
    output_resolution = str(
        options.get("resolution", "1080p" if job_type == "encoder_compatibility" else "source")
    )
    if output_resolution not in RESOLUTION_PRESETS:
        raise EncoderError("invalid_resolution")
    out_width, out_height = output_dimensions(
        output_resolution, int(width), int(height), aspect=_display_aspect(video)
    )
    if out_width > int(width) or out_height > int(height):
        raise EncoderError("upscale_not_allowed")
    scale_filter = []
    if (out_width, out_height) != (int(width), int(height)) or video.get("sample_aspect_ratio") not in (
        None,
        "unknown",
        "1:1",
    ):
        scale_filter.append(f"scale={out_width}:{out_height}:flags=lanczos")
    scale_filter.extend(fps_filter)
    scale_filter.extend(["setsar=1", "format=yuv420p"])
    filter_chain = ",".join(scale_filter)

    is_hdr = bool(analysis.get("is_hdr") or video.get("is_hdr"))
    hdr_to_sdr = bool(options.get("hdr_to_sdr", False))
    if is_hdr and not hdr_to_sdr:
        raise EncoderError("hdr_requires_explicit_policy")
    if is_hdr and hdr_to_sdr:
        filters = detect_encoder_filters(registry.ffmpeg_path)
        if not {"zscale", "tonemap"}.issubset(filters):
            raise EncoderError("hdr_tonemap_unavailable")
        filter_chain = (
            "zscale=transfer=linear:npl=100,tonemap=tonemap=hable:desat=0,"
            + f"zscale=primaries=bt709:transfer=bt709:matrix=bt709:range=tv,{filter_chain}"
        )
        metadata["warnings"].append(
            "HDR input is explicitly tone-mapped to SDR; HDR information is not preserved."
        )

    if fps_policy == "source":
        metadata_args.extend(["-fps_mode", "passthrough"])
        # An inferred nominal frame grid shifts irregular timestamps, even in passthrough.
        metadata_args.extend(mpeg4_timing(video) if encoder == "mpeg4" else ["-enc_time_base:v", "demux"])
    if is_hdr:
        metadata_args.extend(
            ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
        )
    audio_bitrate = options.get("audio_bitrate", 160_000)
    if audio_bitrate not in AUDIO_BITRATES:
        raise EncoderError("invalid_audio_bitrate")
    speed_key = options.get("speed_preset", "balanced")
    if speed_key not in SPEED_PRESETS:
        raise EncoderError("invalid_speed_preset")
    preset = SPEED_PRESETS[speed_key]
    metadata["options"] = {
        "resolution": output_resolution,
        "output_width": out_width,
        "output_height": out_height,
        "fps": fps_policy,
        "video_encoder": encoder,
        "audio_encoder": audio_encoder,
        "audio_bitrate": audio_bitrate,
        "speed_preset": speed_key,
        "filter_chain": filter_chain,
        "hdr_to_sdr": hdr_to_sdr,
    }
    if len(analysis.get("audio") or []) > 1:
        metadata["warnings"].append("Only the first audio track is mapped in this output profile.")
    if int(video.get("bit_depth") or 8) > 8:
        metadata["warnings"].append(
            "The current mobile output profile is 8-bit yuv420p; source bit depth is reduced."
        )
    if int(analysis.get("subtitle_count") or 0) > 0:
        metadata["warnings"].append("Subtitle streams are not embedded in this MP4 output profile.")

    if job_type == "encoder_compress_target":
        target_size = options.get("target_size_bytes")
        duration = analysis.get("duration_seconds")
        if not isinstance(target_size, int) or target_size < 1_000_000 or target_size > 1_073_741_824:
            raise EncoderError("invalid_target_size")
        if not duration:
            raise EncoderError("duration_unknown_target_size_unavailable")
        bitrate = calculate_target_bitrate(
            target_size, float(duration), int(audio_bitrate) if (analysis.get("audio") or []) else 0
        )
        reference_floor = {
            "2160p": 3_000_000,
            "1440p": 1_800_000,
            "1080p": 900_000,
            "720p": 450_000,
            "480p": 250_000,
            "360p": 150_000,
            "source": 900_000,
        }
        floor_bps = reference_floor[output_resolution]
        if output_resolution == "source":
            floor_bps = next(
                (
                    floor
                    for limit, floor in [
                        (360, 150000),
                        (480, 250000),
                        (720, 450000),
                        (1080, 900000),
                        (1440, 1800000),
                        (math.inf, 3000000),
                    ]
                    if min(out_width, out_height) <= limit
                )
            )
        if bitrate.video_bps < floor_bps:
            metadata["warnings"].append(
                "Target size implies a very low video bitrate; visible quality loss is likely."
            )
            metadata["feasibility"] = "aggressive"
        else:
            metadata["feasibility"] = "estimate_only"
        metadata["quality_mode"] = "target_size_lossy"
        metadata["lossless"] = False
        metadata["target_size_bytes"] = target_size
        metadata["target_bitrate"] = {
            "total_bps": bitrate.total_bps,
            "video_bps": bitrate.video_bps,
            "audio_bps": bitrate.audio_bps,
            "overhead_fraction": bitrate.overhead_fraction,
        }
        metadata["options"].update(metadata["target_bitrate"])
        metadata["options"].update(
            {
                "target_size_bytes": target_size,
                "pass_encoder": encoder,
                "pass_preset": preset if encoder == "libx264" else None,
            }
        )
        speed_args = ("-preset", preset) if encoder == "libx264" else ()
        args = tuple(
            [
                "-map",
                video_map,
                "-map",
                "0:a:0?",
                *metadata_args,
                "-vf",
                filter_chain,
                "-c:v",
                encoder,
                *speed_args,
                "-b:v",
                str(bitrate.video_bps),
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                audio_encoder,
                "-b:a",
                str(audio_bitrate),
                "-movflags",
                "+faststart",
            ]
        )
        profile = FormatProfile(
            "encoder_target_size",
            "video",
            "MP4 target-size two-pass",
            "mp4",
            "video/mp4",
            (extension,),
            "ffmpeg",
            ffmpeg_args=args,
            muxer="mp4",
            required_encoders=(encoder, audio_encoder),
            required_muxers=("mp4",),
        )
        return profile, metadata

    quality_key = options.get("quality_preset", "high")
    if quality_key not in QUALITY_CRF:
        raise EncoderError("invalid_quality_preset")
    crf = QUALITY_CRF[quality_key]
    if job_type == "encoder_compatibility":
        metadata["quality_mode"] = "compatibility_transcode"
        if output_resolution == "source":
            metadata["warnings"].append(
                "Resolution is retained; this may not solve a high-resolution decoder limitation."
            )
        else:
            metadata["warnings"].append(
                f"Resolution is fitted to a maximum {out_width}x{out_height}; this is not lossless."
            )
    elif job_type in {"encoder_compress_quality", "encoder_advanced"}:
        metadata["quality_mode"] = "near_lossless_quality_based"
        metadata["warnings"].append("Quality-based encoding is lossy; output size depends on video content.")
    else:
        raise EncoderError("invalid_encoder_job_type")
    metadata["lossless"] = False
    quality_args = (
        ["-crf", str(crf)]
        if encoder == "libx264"
        else ["-q:v", str({"maximum": 2, "high": 3, "balanced": 5, "smaller": 7}[quality_key])]
    )
    speed_args = ["-preset", preset] if encoder == "libx264" else []
    args = tuple(
        [
            "-map",
            video_map,
            "-map",
            "0:a:0?",
            *metadata_args,
            "-vf",
            filter_chain,
            "-c:v",
            encoder,
            *speed_args,
            *quality_args,
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            audio_encoder,
            "-b:a",
            str(audio_bitrate),
            "-movflags",
            "+faststart",
        ]
    )
    profile_label = (
        "MP4 H.264/AAC quality encode"
        if encoder == "libx264"
        else "MP4 MPEG-4/AAC quality encode (limited compatibility)"
    )
    profile = FormatProfile(
        "encoder_quality",
        "video",
        profile_label,
        "mp4",
        "video/mp4",
        (extension,),
        "ffmpeg",
        ffmpeg_args=args,
        muxer="mp4",
        required_encoders=(encoder, audio_encoder),
        required_muxers=("mp4",),
    )
    metadata["options"].update({"quality_preset": quality_key})
    if encoder == "libx264":
        metadata["options"]["crf"] = crf
    else:
        metadata["options"]["q_v"] = int(quality_args[1])
        metadata["options"].pop("speed_preset", None)
    return profile, metadata


def check_pass_stats(prefix: Path, encoder: str, cancel_event=None) -> None:
    """Fail before pass two when the private statistics are missing or truncated."""
    path = prefix.with_name(prefix.name + "-0.log")
    try:
        if path.is_symlink() or not path.is_file():
            raise EncoderError("pass_stats_invalid")
        with path.open("rb") as stream:
            if encoder == "libx264":
                header = stream.readline(65536)
                if not header.startswith(b"#options: ") or not header.endswith(b"\n"):
                    raise EncoderError("pass_stats_invalid")
                if b"mbtree=1" in header:
                    tree = path.with_name(path.name + ".mbtree")
                    if tree.is_symlink() or not tree.is_file() or tree.stat().st_size == 0:
                        raise EncoderError("pass_stats_invalid")
            frames = 0
            while row := stream.readline(65536):
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("cancelled")
                if not re.match(rb"^in:\d+ out:\d+ type:", row) or not row.rstrip().endswith(b";"):
                    raise EncoderError("pass_stats_invalid")
                frames += 1
            if frames == 0:
                raise EncoderError("pass_stats_invalid")
    except InterruptedError:
        raise
    except OSError as exc:
        raise EncoderError("pass_stats_invalid") from exc


def build_target_size_commands(
    executable: str,
    source: Path,
    partial_output: Path,
    passlog_path: Path,
    profile: FormatProfile,
) -> tuple[list[str], list[str]]:
    """Build deterministic FFmpeg two-pass argv. Only validated server paths/options enter here."""
    args = list(profile.ffmpeg_args)
    # Remove output-only audio and faststart options from pass 1.
    pass1 = [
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
    ]
    preset_args = ["-preset", args[args.index("-preset") + 1]] if "-preset" in args else []
    video_map = args[args.index("-map") + 1]
    pass1 += [
        "-map",
        video_map,
        *(["-fps_mode", "passthrough"] if "-fps_mode" in args else []),
        *(
            ["-enc_time_base:v", args[args.index("-enc_time_base:v") + 1]]
            if "-enc_time_base:v" in args
            else []
        ),
        "-vf",
        args[args.index("-vf") + 1],
        "-c:v",
        args[args.index("-c:v") + 1],
        *preset_args,
        "-b:v",
        args[args.index("-b:v") + 1],
        "-pix_fmt",
        "yuv420p",
        "-pass",
        "1",
        "-passlogfile",
        str(passlog_path),
        "-an",
        "-f",
        "null",
        "-",
    ]
    pass2 = [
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
    ]
    pass2 += [*args, "-pass", "2", "-passlogfile", str(passlog_path), "-f", "mp4", str(partial_output)]
    return pass1, pass2


def build_comparison(
    input_metadata: dict[str, Any], output_metadata: dict[str, Any], plan: dict[str, Any]
) -> dict[str, Any]:
    input_size = int(input_metadata.get("size_bytes") or 0)
    output_size = int(output_metadata.get("size_bytes") or 0)
    reduction = round((1 - output_size / input_size) * 100, 2) if input_size > 0 else None
    warnings = list(plan.get("warnings") or [])
    target_size = plan.get("target_size_bytes")
    target_deviation = None
    if isinstance(target_size, int) and target_size > 0:
        target_delta = output_size - target_size
        target_deviation = round(target_delta * 100 / target_size, 2) or 0.0
        # Exactly 5% is allowed. Compare the bytes before rounding the display value.
        if abs(target_delta) * 20 > target_size:
            warnings.append(
                f"Actual output differs from the target size by {target_delta:+d} bytes "
                "(outside ±5%). The target size is an estimate."
            )
    return {
        "input": {
            "size_bytes": input_size,
            "duration_seconds": input_metadata.get("duration_seconds"),
            "width": input_metadata.get("video", {}).get("display_width"),
            "height": input_metadata.get("video", {}).get("display_height"),
            "codec": input_metadata.get("video", {}).get("codec"),
            **frame_rates(input_metadata.get("video", {})),
        },
        "output": {
            "size_bytes": output_size,
            "duration_seconds": output_metadata.get("duration_seconds"),
            "width": output_metadata.get("video", {}).get("display_width"),
            "height": output_metadata.get("video", {}).get("display_height"),
            "codec": output_metadata.get("video", {}).get("codec"),
            **frame_rates(output_metadata.get("video", {})),
        },
        "size_change_percent": 100 * (output_size - input_size) / input_size
        if input_size > 0 and output_size > 0
        else None,
        "size_difference_bytes": output_size - input_size,
        "size_reduction_percent": reduction,
        "target_size_bytes": target_size,
        "target_deviation_percent": target_deviation,
        "quality_mode": plan.get("quality_mode"),
        "lossless": bool(plan.get("lossless")),
        "provider": plan.get("provider", "local"),
        "validation": "passed",
        "warnings": warnings,
        "options": plan.get("options") or {},
    }

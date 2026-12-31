from __future__ import annotations

import json
import math
import re
import struct
import subprocess
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

from batchconv.media.errors import EncoderError
from batchconv.media.timing import frame_rates


def _fraction(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A", "0:0"}:
        return None
    try:
        parsed = Fraction(value.replace(":", "/"))
        return float(parsed) if parsed.denominator else None
    except (ValueError, ZeroDivisionError):
        return None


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

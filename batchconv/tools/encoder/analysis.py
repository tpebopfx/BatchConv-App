from __future__ import annotations

from pathlib import Path
from typing import Any

from batchconv.formats import engine_path
from batchconv.media.errors import EncoderError
from batchconv.media.probe import (
    _normalize_stream,
    _probe_with_android,
    _probe_with_ffmpeg_text,
    _safe_float,
    _safe_int,
)
from batchconv.media.timing import main_video_stream
from batchconv.tools.encoder.options import VIDEO_EXTENSIONS


def analyze_video(path: Path, display_name: str, ffmpeg_path: str | None, *, probe) -> dict[str, Any]:
    path = path.resolve()
    if not path.is_file() or path.stat().st_size <= 0:
        raise EncoderError("invalid_media_file")
    extension = Path(display_name).suffix.lower()
    if extension not in VIDEO_EXTENSIONS:
        raise EncoderError("unsupported_video_format")
    ffprobe = engine_path("ffprobe")
    payload = probe(path, ffprobe) if ffprobe else None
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

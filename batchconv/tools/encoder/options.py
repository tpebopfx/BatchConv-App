from __future__ import annotations

from typing import Any

from batchconv.media.errors import EncoderError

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

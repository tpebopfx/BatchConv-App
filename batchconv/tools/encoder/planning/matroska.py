from __future__ import annotations

from typing import Any

from batchconv.formats import FormatProfile, FormatRegistry
from batchconv.media.errors import EncoderError


def build_matroska(
    registry: FormatRegistry,
    extension: str,
    video_map: str,
    metadata_args: list[str],
    metadata: dict[str, Any],
) -> tuple[FormatProfile, dict[str, Any]]:
    """Keep stream copy and lossless FFV1 isolated from MP4 transformations."""
    job_type = metadata["job_type"]
    analysis = metadata["source_analysis"]
    video = analysis["video"]
    muxers, encoders = registry.muxers, registry.encoders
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
            "pixel_format": pixel_format,
        }
        return profile, metadata

    raise EncoderError("invalid_encoder_job_type")

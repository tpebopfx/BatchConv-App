from __future__ import annotations

from pathlib import Path
from typing import Any

from batchconv.formats import FormatProfile, FormatRegistry
from batchconv.media.errors import EncoderError
from batchconv.media.timing import mpeg4_timing
from batchconv.tools.encoder.analysis.geometry import _display_aspect, output_dimensions
from batchconv.tools.encoder.options import (
    SPEED_PRESETS,
    VIDEO_EXTENSIONS,
    validate_encoder_options,
)

from .matroska import build_matroska
from .quality import apply_quality
from .target_size import apply_target_size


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
    *,
    filters_for,
) -> tuple[FormatProfile, dict[str, Any]]:
    """Build a closed, validated FFmpeg profile; never accepts raw FFmpeg arguments."""
    if not isinstance(options, dict):
        raise EncoderError("invalid_encoder_options")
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
    metadata_args = (
        ["-map_metadata", "0", "-map_chapters", "0"]
        if options["preserve_metadata"]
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
    if job_type in {"encoder_remux", "encoder_lossless"}:
        return build_matroska(registry, extension, video_map, metadata_args, metadata)

    if "mp4" not in muxers:
        raise EncoderError("muxer_unavailable")
    encoder = _encoder_name(registry)
    audio_encoder = "aac" if "aac" in encoders else None
    if audio_encoder is None:
        raise EncoderError("audio_encoder_unavailable")
    output_resolution = options["resolution"]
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
    fps_policy = options["fps"]
    if fps_policy != "source":
        scale_filter.append(f"fps=fps={fps_policy}")
    scale_filter.extend(["setsar=1", "format=yuv420p"])
    filter_chain = ",".join(scale_filter)

    is_hdr = bool(analysis.get("is_hdr") or video.get("is_hdr"))
    hdr_to_sdr = options["hdr_to_sdr"]
    if is_hdr and not hdr_to_sdr:
        raise EncoderError("hdr_requires_explicit_policy")
    if is_hdr and hdr_to_sdr:
        filters = filters_for(registry.ffmpeg_path)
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
    audio_bitrate = options["audio_bitrate"]
    speed_key = options["speed_preset"]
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
        profile_id = "encoder_target_size"
        profile_label = "MP4 target-size two-pass"
        rate_args = apply_target_size(options, metadata, preset)
    else:
        profile_id = "encoder_quality"
        rate_args = apply_quality(options, metadata)
        profile_label = (
            "MP4 H.264/AAC quality encode"
            if encoder == "libx264"
            else "MP4 MPEG-4/AAC quality encode (limited compatibility)"
        )

    speed_args = ["-preset", preset] if encoder == "libx264" else []
    args = (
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
        *rate_args,
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        audio_encoder,
        "-b:a",
        str(audio_bitrate),
        "-movflags",
        "+faststart",
    )
    profile = FormatProfile(
        profile_id,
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
    return profile, metadata

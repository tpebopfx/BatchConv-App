from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from batchconv.formats import FormatProfile, FormatRegistry
from batchconv.media.errors import EncoderError
from batchconv.media.timing import mpeg4_timing
from batchconv.tools.encoder.bitrate import calculate_target_bitrate
from batchconv.tools.encoder.geometry import _display_aspect, output_dimensions
from batchconv.tools.encoder.options import (
    AUDIO_BITRATES,
    QUALITY_CRF,
    RESOLUTION_PRESETS,
    SPEED_PRESETS,
    VIDEO_EXTENSIONS,
    validate_encoder_options,
)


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

from __future__ import annotations

import math
from typing import Any

from batchconv.media.errors import EncoderError

from .bitrate import calculate_target_bitrate


def apply_target_size(options: dict[str, Any], metadata: dict[str, Any], preset: str) -> tuple[str, str]:
    """Add the stream budget and save the encoder settings for both passes."""
    analysis = metadata["source_analysis"]
    output = metadata["options"]
    encoder = output["video_encoder"]
    output_resolution = output["resolution"]
    out_width, out_height = output["output_width"], output["output_height"]
    audio_bitrate = output["audio_bitrate"]
    target_size = options["target_size_bytes"]
    duration = analysis.get("duration_seconds")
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
    output.update(metadata["target_bitrate"])
    output.update(
        {
            "target_size_bytes": target_size,
            "pass_encoder": encoder,
            "pass_preset": preset if encoder == "libx264" else None,
        }
    )
    return "-b:v", str(bitrate.video_bps)

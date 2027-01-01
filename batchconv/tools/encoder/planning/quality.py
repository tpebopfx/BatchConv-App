from __future__ import annotations

from typing import Any

from batchconv.media.errors import EncoderError

from ..options import QUALITY_CRF


def apply_quality(options: dict[str, Any], metadata: dict[str, Any]) -> tuple[str, str]:
    """Set quality controls for H.264 or the MPEG-4 fallback."""
    job_type = metadata["job_type"]
    output = metadata["options"]
    encoder = output["video_encoder"]
    output_resolution = output["resolution"]
    out_width, out_height = output["output_width"], output["output_height"]
    quality_key = options["quality_preset"]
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
    elif job_type == "encoder_compress_quality":
        metadata["quality_mode"] = "near_lossless_quality_based"
        metadata["warnings"].append("Quality-based encoding is lossy; output size depends on video content.")
    else:
        raise EncoderError("invalid_encoder_job_type")
    metadata["lossless"] = False
    output["quality_preset"] = quality_key
    if encoder == "libx264":
        output["crf"] = QUALITY_CRF[quality_key]
        return "-crf", str(output["crf"])

    output["q_v"] = {"maximum": 2, "high": 3, "balanced": 5, "smaller": 7}[quality_key]
    output.pop("speed_preset", None)
    return "-q:v", str(output["q_v"])

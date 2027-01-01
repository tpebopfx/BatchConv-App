from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from batchconv.media.errors import EncoderError
from batchconv.tools.encoder.options import VIDEO_EXTENSIONS, validate_encoder_options


def build_colab_manifest(
    source_name: str, source_size: int, job_type: str, options: dict[str, Any], source_sha256: str
) -> dict[str, Any]:
    """Create a portable Colab handoff. It contains no local paths, tokens, or argv."""
    from batchconv.handoff import HandoffNameError, portable_name

    normalized = validate_encoder_options(job_type, options)
    try:
        name = portable_name(source_name)
    except HandoffNameError as exc:
        raise EncoderError("handoff_filename") from exc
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

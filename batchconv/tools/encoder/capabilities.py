from __future__ import annotations

import re
import subprocess
from typing import Any

from batchconv.formats import FormatRegistry, engine_path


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


def encoder_capabilities(registry: FormatRegistry, *, filters_for) -> dict[str, Any]:
    filters = filters_for(registry.ffmpeg_path)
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

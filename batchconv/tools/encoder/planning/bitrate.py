from __future__ import annotations

import math
from dataclasses import dataclass

from batchconv.media.errors import EncoderError


@dataclass(frozen=True, slots=True)
class TargetBitrate:
    total_bps: int
    video_bps: int
    audio_bps: int
    overhead_fraction: float


def calculate_target_bitrate(
    target_size_bytes: int,
    duration_seconds: float,
    audio_bitrate_bps: int,
    overhead_fraction: float = 0.015,
) -> TargetBitrate:
    if (
        type(target_size_bytes) is not int
        or type(duration_seconds) not in (int, float)
        or target_size_bytes <= 0
        or not math.isfinite(duration_seconds)
        or duration_seconds <= 0
    ):
        raise EncoderError("invalid_target_size")
    if audio_bitrate_bps < 0 or not 0 <= overhead_fraction < 0.25:
        raise EncoderError("invalid_bitrate_options")
    total_bps = int(target_size_bytes * 8 / duration_seconds)
    usable_bps = int(total_bps * (1.0 - overhead_fraction))
    video_bps = usable_bps - audio_bitrate_bps
    if video_bps < 100000:
        raise EncoderError("target_size_impossible_audio_budget")
    return TargetBitrate(total_bps, video_bps, audio_bitrate_bps, overhead_fraction)

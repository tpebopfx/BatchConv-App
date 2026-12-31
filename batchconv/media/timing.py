from __future__ import annotations

import re
from fractions import Fraction
from typing import Any


def _rate(value: Any) -> Fraction | None:
    """Read positive rational metadata without passing through binary floating point."""
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,10}(?:[/:.][0-9]{1,10})?", text):
        return None
    try:
        rate = Fraction(text.replace(":", "/"))
    except ZeroDivisionError:
        return None
    return rate if rate > 0 else None


def main_video_stream(streams: list[dict]) -> dict:
    """Match the first non-artwork video used for FFmpeg's 0:V:0 mapping."""
    return next(
        (
            s
            for s in streams
            if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")
        ),
        {},
    )


def frame_rates(stream: dict) -> dict:
    """Keep average and nominal rates distinct. Their difference alone does not prove VFR."""
    avg = _rate(stream.get("avg_frame_rate"))
    nominal = _rate(stream.get("r_frame_rate"))
    return {
        "avg_frame_rate": f"{avg.numerator}/{avg.denominator}" if avg else None,
        "r_frame_rate": f"{nominal.numerator}/{nominal.denominator}" if nominal else None,
        "frame_rate_estimated": bool(stream.get("frame_rate_estimated")),
    }


def mpeg4_timing(video: dict) -> list[str]:
    """MPEG-4 Part 2 cannot encode a time-base denominator above 65535."""
    base = _rate(video.get("time_base"))
    if base and base.denominator <= 65535:
        return ["-enc_time_base:v", "demux"]
    rates = frame_rates(video)
    if not rates["avg_frame_rate"] or rates["avg_frame_rate"] != rates["r_frame_rate"]:
        # A fine supported tick avoids snapping irregular times to a nominal frame grid.
        return ["-enc_time_base:v", "1:60000"]
    if base and base.numerator == 1 and base.denominator <= 2**31 - 1:
        # The encoder can approximate a constant interval. Store it in the original MP4 ticks.
        return ["-video_track_timescale", str(base.denominator)]
    return []

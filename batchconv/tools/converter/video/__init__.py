"""Resolve usable video inputs for the current FFmpeg installation."""

from batchconv.media.profile import FormatProfile

from ..ffmpeg_profiles import supported_outputs
from .formats import PROFILES, VIDEO_DEMUXERS


def profiles(runtime) -> dict[str, FormatProfile]:
    inputs = tuple(ext for ext, demuxer in VIDEO_DEMUXERS.items() if demuxer in runtime.demuxers)
    return supported_outputs(runtime, PROFILES, inputs)

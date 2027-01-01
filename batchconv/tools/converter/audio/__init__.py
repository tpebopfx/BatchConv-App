"""Resolve usable audio inputs for the current FFmpeg installation."""

from batchconv.media.profile import FormatProfile

from ..ffmpeg_profiles import supported_outputs
from .formats import AUDIO_DEMUXERS, AUDIO_INPUT_DECODERS, PROFILES


def profiles(runtime) -> dict[str, FormatProfile]:
    inputs = tuple(
        ext
        for ext, demuxer in AUDIO_DEMUXERS.items()
        if demuxer in runtime.demuxers and AUDIO_INPUT_DECODERS.get(ext, set()).intersection(runtime.decoders)
    )
    return supported_outputs(runtime, PROFILES, inputs)

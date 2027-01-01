"""Bind output templates to inputs that this installation can read."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from batchconv.media.profile import FormatProfile

if TYPE_CHECKING:
    from batchconv.formats import FormatRegistry


def supported_outputs(
    runtime: FormatRegistry, templates: tuple[FormatProfile, ...], inputs: tuple[str, ...]
) -> dict[str, FormatProfile]:
    if not runtime.ffmpeg_path or not inputs:
        return {}
    return {
        profile.profile_id: replace(profile, accepted_input_extensions=inputs)
        for profile in templates
        if runtime.encoders.issuperset(profile.required_encoders)
        and runtime.decoders.issuperset(profile.required_decoders)
        and runtime.muxers.issuperset(profile.required_muxers)
    }

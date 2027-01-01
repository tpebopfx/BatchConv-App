"""Compatible public encoder API. Policy, probing and two-pass execution live in focused modules."""

from __future__ import annotations

import subprocess as subprocess
from pathlib import Path
from typing import Any

from batchconv.media.errors import EncoderError as EncoderError
from batchconv.media.probe import _android_frame_rate as _android_frame_rate
from batchconv.media.probe import _fraction as _fraction
from batchconv.media.probe import _normalize_stream as _normalize_stream
from batchconv.media.probe import _probe_with_android as _probe_with_android
from batchconv.media.probe import _probe_with_ffmpeg_text as _probe_with_ffmpeg_text
from batchconv.media.probe import _probe_with_ffprobe as _probe_with_ffprobe
from batchconv.media.probe import _safe_float as _safe_float
from batchconv.media.probe import _safe_int as _safe_int
from batchconv.media.timing import _rate as _rate
from batchconv.media.timing import frame_rates as frame_rates
from batchconv.media.timing import main_video_stream as main_video_stream
from batchconv.media.timing import mpeg4_timing as mpeg4_timing
from batchconv.tools.encoder.analysis.comparison import build_comparison as build_comparison
from batchconv.tools.encoder.analysis.geometry import _display_aspect as _display_aspect
from batchconv.tools.encoder.analysis.geometry import fit_even_dimensions as fit_even_dimensions
from batchconv.tools.encoder.analysis.geometry import output_dimensions as output_dimensions
from batchconv.tools.encoder.analysis.geometry import resolution_box as resolution_box
from batchconv.tools.encoder.analysis.geometry import resolution_choices as resolution_choices
from batchconv.tools.encoder.capabilities import detect_encoder_filters as detect_encoder_filters
from batchconv.tools.encoder.execution.two_pass import (
    build_target_size_commands as build_target_size_commands,
)
from batchconv.tools.encoder.execution.two_pass import check_pass_stats as check_pass_stats
from batchconv.tools.encoder.manifest import build_colab_manifest as build_colab_manifest
from batchconv.tools.encoder.options import AUDIO_BITRATES as AUDIO_BITRATES
from batchconv.tools.encoder.options import QUALITY_CRF as QUALITY_CRF
from batchconv.tools.encoder.options import RESOLUTION_PRESETS as RESOLUTION_PRESETS
from batchconv.tools.encoder.options import SPEED_PRESETS as SPEED_PRESETS
from batchconv.tools.encoder.options import VIDEO_EXTENSIONS as VIDEO_EXTENSIONS
from batchconv.tools.encoder.options import validate_encoder_options as validate_encoder_options
from batchconv.tools.encoder.planning.bitrate import TargetBitrate as TargetBitrate
from batchconv.tools.encoder.planning.bitrate import calculate_target_bitrate as calculate_target_bitrate
from batchconv.tools.encoder.planning.builder import _encoder_name as _encoder_name

from .formats import FormatProfile, FormatRegistry
from .tools.encoder import analysis as _analysis
from .tools.encoder import capabilities as _capabilities
from .tools.encoder import planning as _plan


def analyze_video(path: Path, display_name: str, ffmpeg_path: str | None = None) -> dict[str, Any]:
    return _analysis.analyze_video(path, display_name, ffmpeg_path, probe=_probe_with_ffprobe)


def encoder_capabilities(registry: FormatRegistry) -> dict[str, Any]:
    return _capabilities.encoder_capabilities(registry, filters_for=detect_encoder_filters)


def build_encoder_profile(
    registry: FormatRegistry, analysis: dict[str, Any], job_type: str, options: dict[str, Any]
) -> tuple[FormatProfile, dict[str, Any]]:
    return _plan.build_encoder_profile(
        registry, analysis, job_type, options, filters_for=detect_encoder_filters
    )

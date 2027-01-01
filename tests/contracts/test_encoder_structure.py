"""The media planner is portable and its legacy entry points remain callable."""

import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from batchconv import encoder
from batchconv.tools.encoder import analysis, bitrate, comparison, geometry, plan, two_pass
from batchconv.tools.encoder.planning import build_encoder_profile


def test_legacy_encoder_imports_share_implementations():
    assert analysis.analyze_video is analysis.source.analyze_video
    assert plan.build_encoder_profile is build_encoder_profile
    assert plan._encoder_name is encoder._encoder_name
    assert geometry.resolution_choices is encoder.resolution_choices
    assert comparison.build_comparison is encoder.build_comparison
    assert bitrate.TargetBitrate is encoder.TargetBitrate
    assert bitrate.calculate_target_bitrate is encoder.calculate_target_bitrate
    assert two_pass.build_target_size_commands is encoder.build_target_size_commands
    assert two_pass.check_pass_stats is encoder.check_pass_stats


def test_planning_needs_no_execution_runtime():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from types import SimpleNamespace
for dependency in ("PIL", "batchconv.jobs", "batchconv.compute", "batchconv.handoff",
                   "batchconv.tools.encoder.execution", "batchconv.tools.encoder.two_pass"):
    sys.modules[dependency] = None
from batchconv.tools.encoder.planning import build_encoder_profile
runtime = SimpleNamespace(ffmpeg_path='fixture', encoders=set(), muxers={'matroska'})
profile, result = build_encoder_profile(runtime, {'video':{'width':641,'height':481}},
                                       'encoder_remux', {}, filters_for=None)
assert profile.muxer == 'matroska' and result['options']['video_codec'] == 'copy'
""",
        ],
        timeout=8,
        check=True,
    )


@pytest.mark.parametrize("codec", ["libx264", "mpeg4"])
@pytest.mark.parametrize("audio", [True, False])
def test_rate_modes_keep_options_and_pass_arguments_separate(codec, audio):
    runtime = SimpleNamespace(ffmpeg_path="fixture", muxers={"mp4"}, encoders={codec, "aac"})
    source = {
        "name": "clip.mkv",
        "duration_seconds": 90.0,
        "video": {
            "index": 2,
            "width": 1307,
            "height": 735,
            "time_base": "1/90000",
            "avg_frame_rate": "2877/100",
        },
        "audio": [{"sample_fmt": "s16"}] if audio else [],
    }
    options = {"preserve_metadata": False, "speed_preset": "fastest", "quality_preset": "smaller"}
    original = deepcopy((source, options))
    quality, details = encoder.build_encoder_profile(runtime, source, "encoder_compress_quality", options)
    saved = deepcopy(details)
    target, metadata = encoder.build_encoder_profile(
        runtime, source, "encoder_compress_target", dict(options, target_size_bytes=8_000_000)
    )
    assert original == (source, options)
    assert saved == details
    assert "target_bitrate" not in details
    assert not {"q_v", "quality_preset", "crf"}.intersection(metadata["options"])
    assert metadata["target_bitrate"]["audio_bps"] == (160000 if audio else 0)
    assert metadata["options"]["pass_encoder"] == codec
    assert metadata["options"]["pass_preset"] == ("veryfast" if codec == "libx264" else None)
    assert details["options"].get("speed_preset") == ("fastest" if codec == "libx264" else None)
    assert "-b:v" not in quality.ffmpeg_args
    flag, value = ("-crf", "27") if codec == "libx264" else ("-q:v", "7")
    assert quality.ffmpeg_args[quality.ffmpeg_args.index(flag) + 1] == value
    first, second = encoder.build_target_size_commands(
        "ffmpeg", Path("clip.mkv"), Path("out.part"), Path("stats"), target
    )
    assert "-an" in first and "-c:a" not in first and "-c:a" in second
    for command in (first, second):
        assert "-crf" not in command and "-q:v" not in command
        assert ("-preset" in command) == (codec == "libx264")
        assert command[command.index("-map") + 1] == "0:2"
        assert command[command.index("-b:v") + 1] == str(metadata["target_bitrate"]["video_bps"])
        for arg in ("-vf", "-enc_time_base:v", "-fps_mode", "-c:v", "-pix_fmt"):
            assert command[command.index(arg) + 1] == quality.ffmpeg_args[quality.ffmpeg_args.index(arg) + 1]

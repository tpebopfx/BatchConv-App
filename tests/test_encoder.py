import shutil
import subprocess

import pytest

from batchconv.encoder import (
    EncoderError,
    analyze_video,
    build_comparison,
    build_encoder_profile,
    build_target_size_commands,
    calculate_target_bitrate,
    encoder_capabilities,
    fit_even_dimensions,
    resolution_box,
)
from batchconv.formats import FormatRegistry


def sample_analysis(width=3840, height=2160, *, duration=120.0, is_hdr=False, bit_depth=8):
    return {
        "name": "sample.mp4",
        "size_bytes": 120 * 1024 * 1024,
        "duration_seconds": duration,
        "container": "mov,mp4,m4a,3gp,3g2,mj2",
        "overall_bitrate_bps": 8_000_000,
        "video": {
            "codec": "hevc",
            "codec_long_name": "H.265",
            "profile": "Main 10" if bit_depth > 8 else "Main",
            "width": width,
            "height": height,
            "display_width": width,
            "display_height": height,
            "fps": 30.0,
            "pixel_format": "yuv420p10le" if bit_depth > 8 else "yuv420p",
            "bit_depth": bit_depth,
            "is_hdr": is_hdr,
            "color_primaries": "bt2020" if is_hdr else "bt709",
            "color_transfer": "smpte2084" if is_hdr else "bt709",
            "color_space": "bt2020nc" if is_hdr else "bt709",
        },
        "audio": [{"codec": "aac", "channels": 2, "sample_rate": 48000}],
        "subtitle_count": 0,
        "chapter_count": 0,
        "is_hdr": is_hdr,
        "warnings": [],
    }


def fake_registry(encoders=None, muxers=None, ffmpeg_path="/usr/bin/ffmpeg"):
    return FormatRegistry(
        ffmpeg_path=ffmpeg_path,
        encoders=set(encoders or {"libx264", "aac", "ffv1", "flac"}),
        decoders={"h264", "aac", "hevc"},
        muxers=set(muxers or {"mp4", "matroska"}),
        demuxers={"mov", "matroska", "avi", "mpegts", "webm"},
    )


def test_fit_dimensions_preserves_portrait_and_prevents_upscale():
    assert fit_even_dimensions(3840, 2160, 1920, 1080) == (1920, 1080)
    assert fit_even_dimensions(2160, 3840, 1080, 1920) == (1080, 1920)
    assert fit_even_dimensions(720, 1280, 1920, 1080) == (608, 1080)
    assert resolution_box("1080p", 2160, 3840) == (1080, 1920)
    with pytest.raises(EncoderError):
        fit_even_dimensions(0, 1080, 1920, 1080)


def test_target_bitrate_respects_audio_budget_and_validates_impossible_size():
    # 25 MiB over 120 seconds, with 160 kbps audio.
    plan = calculate_target_bitrate(25 * 1024 * 1024, 120.0, 160_000)
    assert plan.total_bps > 1_700_000
    assert plan.video_bps < plan.total_bps
    with pytest.raises(EncoderError, match="target_size_impossible_audio_budget"):
        calculate_target_bitrate(1_000_000, 600.0, 256_000)


def test_target_size_profile_is_explicitly_lossy_and_uses_two_pass():
    registry = fake_registry()
    profile, plan = build_encoder_profile(
        registry,
        sample_analysis(),
        "encoder_compress_target",
        {"target_size_bytes": 30 * 1024 * 1024, "resolution": "1080p", "audio_bitrate": 160_000},
    )
    assert plan["lossless"] is False
    assert plan["quality_mode"] == "target_size_lossy"
    assert plan["target_bitrate"]["video_bps"] > 0
    assert "-b:v" in profile.ffmpeg_args
    assert "-crf" not in profile.ffmpeg_args
    pass1, pass2 = build_target_size_commands(
        "/usr/bin/ffmpeg",
        __import__("pathlib").Path("input.mp4"),
        __import__("pathlib").Path("output.part"),
        __import__("pathlib").Path("passlog"),
        profile,
    )
    assert "-pass" in pass1 and pass1[pass1.index("-pass") + 1] == "1"
    assert "-pass" in pass2 and pass2[pass2.index("-pass") + 1] == "2"
    assert "-progress" not in pass1  # runner adds progress when it starts the process


def test_hdr_requires_explicit_tone_mapping_and_filters(tmp_path):
    registry = fake_registry()
    with pytest.raises(EncoderError, match="hdr_requires_explicit_policy"):
        build_encoder_profile(
            registry, sample_analysis(is_hdr=True, bit_depth=10), "encoder_compatibility", {}
        )
    fake_ffmpeg = tmp_path / "ffmpeg-no-filters"
    fake_ffmpeg.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_ffmpeg.chmod(0o755)
    no_filter_registry = fake_registry(ffmpeg_path=str(fake_ffmpeg))
    with pytest.raises(EncoderError, match="hdr_tonemap_unavailable"):
        build_encoder_profile(
            no_filter_registry,
            sample_analysis(is_hdr=True, bit_depth=10),
            "encoder_compatibility",
            {"hdr_to_sdr": True},
        )


def test_strict_lossless_is_separate_from_compression_and_requires_encoders():
    registry = fake_registry()
    profile, plan = build_encoder_profile(registry, sample_analysis(), "encoder_lossless", {})
    assert profile.output_extension == "mkv"
    assert plan["lossless"] is True
    assert plan["quality_mode"] == "strict_lossless_decoded_essence"
    limited = fake_registry(encoders={"libx264", "aac"})
    with pytest.raises(EncoderError, match="lossless_profile_unavailable"):
        build_encoder_profile(limited, sample_analysis(), "encoder_lossless", {})


def test_compatibility_profile_never_upscales_and_labels_downscale_as_lossy():
    registry = fake_registry()
    profile, plan = build_encoder_profile(
        registry, sample_analysis(1280, 720), "encoder_compatibility", {"resolution": "1080p"}
    )
    assert plan["options"]["output_width"] == 1280
    assert plan["lossless"] is False
    assert any("not lossless" in item for item in plan["warnings"])


def test_mpeg4_fallback_does_not_receive_libx264_specific_crf_or_preset():
    registry = fake_registry(encoders={"mpeg4", "aac"})
    profile, plan = build_encoder_profile(
        registry, sample_analysis(), "encoder_compress_quality", {"quality_preset": "high"}
    )
    assert "mpeg4" in profile.ffmpeg_args
    assert "-q:v" in profile.ffmpeg_args
    assert "-crf" not in profile.ffmpeg_args
    assert "-preset" not in profile.ffmpeg_args
    profile, plan = build_encoder_profile(
        registry,
        sample_analysis(),
        "encoder_compress_target",
        {"target_size_bytes": 60 * 1024 * 1024, "audio_bitrate": 128_000},
    )
    assert "-b:v" in profile.ffmpeg_args
    assert "-preset" not in profile.ffmpeg_args


def test_encoder_analysis_uses_ffprobe_when_available(tmp_path):
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    if not ffprobe or not ffmpeg:
        pytest.skip("FFmpeg/ffprobe unavailable")
    sample = tmp_path / "sample.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=320x180:rate=15",
            "-t",
            "1",
            "-c:v",
            "mpeg4",
            "-q:v",
            "4",
            str(sample),
        ],
        check=True,
        timeout=30,
    )
    analysis = analyze_video(sample, sample.name, ffmpeg)
    assert analysis["video"]["width"] == 320
    assert analysis["video"]["height"] == 180
    assert analysis["duration_seconds"] is not None
    assert analysis["analysis_source"] == "ffprobe"


def test_encoder_capabilities_explain_manual_colab_handoff():
    capabilities = encoder_capabilities(fake_registry())
    assert capabilities["cloud_providers"]["colab_notebook"]["mode"] == "manual_handoff"
    assert capabilities["cloud_providers"]["colab_enterprise"]["available"] is False


def test_bt2020_primaries_without_hdr_transfer_are_not_assumed_hdr():
    from batchconv.encoder import _normalize_stream

    stream = _normalize_stream(
        {
            "index": 0,
            "codec_name": "h264",
            "width": 1920,
            "height": 1080,
            "pix_fmt": "yuv420p10le",
            "color_primaries": "bt2020",
            "color_transfer": "bt709",
        }
    )
    assert stream["wide_gamut"] is True
    assert stream["is_hdr"] is False


def test_pq_transfer_is_classified_as_hdr():
    from batchconv.encoder import _normalize_stream

    stream = _normalize_stream(
        {
            "index": 0,
            "codec_name": "hevc",
            "width": 3840,
            "height": 2160,
            "pix_fmt": "yuv420p10le",
            "color_primaries": "bt2020",
            "color_transfer": "smpte2084",
        }
    )
    assert stream["is_hdr"] is True


@pytest.mark.parametrize("target", [1_000_000, 1_000_001, 25_000_000, 25_000_019, 1_073_741_824])
def test_target_warning_uses_exact_bytes_before_display_rounding(target):
    plan = {"target_size_bytes": target, "warnings": ["existing"]}
    original = {"size_bytes": 120_000_000}
    limit = target // 20
    for sign in (-1, 1):
        for distance in (0, 1, limit - 1, limit, limit + 1):
            delta = sign * distance
            report = build_comparison(original, {"size_bytes": target + delta}, plan)
            assert report["target_deviation_percent"] == round(delta * 100 / target, 2)
            assert report["warnings"][0] == "existing"
            assert len(report["warnings"]) == 1 + (distance > limit), (target, delta)
            if distance > limit:
                assert f"{delta:+d} bytes" in report["warnings"][-1]
            assert plan["warnings"] == ["existing"]


def test_target_warning_is_independent_of_size_change_and_absent_without_a_target():
    for original in (10_000_000, 120_000_000):
        result = {"size_bytes": 26_250_001}
        report = build_comparison({"size_bytes": original}, result, {"target_size_bytes": 25_000_000})
        assert report["target_deviation_percent"] == 5.0
        assert report["warnings"] and report["size_difference_bytes"] == 26_250_001 - original
        ordinary = build_comparison({"size_bytes": original}, result, {})
        assert ordinary["target_deviation_percent"] is None and not ordinary["warnings"]

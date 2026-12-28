from batchconv.formats import FormatRegistry


def test_registry_without_ffmpeg_only_exposes_real_pillow_profiles(monkeypatch):
    monkeypatch.setattr(
        "batchconv.formats.detect_ffmpeg_capabilities",
        lambda _path=None: (None, set(), set(), set(), set()),
    )
    registry = FormatRegistry()
    profiles = {profile.profile_id: profile for profile in registry.all()}

    assert "image_to_png" in profiles
    assert "image_to_jpeg" in profiles
    assert "video_mp4_h264_aac" not in profiles
    assert "audio_to_mp3" not in profiles
    assert registry.public_payload()["ffmpeg_available"] is False


def test_registry_requires_all_declared_media_capabilities():
    registry = FormatRegistry(
        ffmpeg_path="/usr/bin/ffmpeg",
        encoders={"mpeg4", "libx264", "aac", "libvpx-vp9", "libopus"},
        muxers={"mp4", "webm"},
        demuxers={"mov", "matroska"},
        decoders={"h264", "aac", "mp3", "flac", "vorbis", "opus", "pcm_s16le"},
    )
    profiles = {profile.profile_id: profile for profile in registry.all()}

    assert "video_mp4_mpeg4_aac" in profiles
    assert "video_mp4_h264_aac" in profiles
    assert "video_webm_vp9_opus" in profiles
    assert profiles["video_mp4_h264_aac"].ffmpeg_args[:4] == ("-map", "0:V:0", "-map", "0:a:0?")


def test_unknown_profile_and_wrong_extension_are_rejected(monkeypatch):
    monkeypatch.setattr(
        "batchconv.formats.detect_ffmpeg_capabilities",
        lambda _path=None: (None, set(), set(), set(), set()),
    )
    registry = FormatRegistry()
    assert registry.get("made_up_profile") is None
    profile = registry.get("image_to_jpeg")
    assert profile is not None
    assert registry.validate_input_extension(profile, "avatar.PNG")
    assert not registry.validate_input_extension(profile, "document.pdf")
    assert not registry.validate_input_extension(profile, "archive.tiff")


def test_registry_payload_includes_mime_limits_defaults_and_verification():
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    payload = registry.public_payload(max_input_bytes=123456)
    jpeg = next(item for item in payload["profiles"] if item["id"] == "image_to_jpeg")
    assert jpeg["input_mime_types"] == ["image/bmp", "image/jpeg", "image/png", "image/webp"]
    assert jpeg["max_input_bytes"] == 123456
    assert jpeg["options"]["quality"] == 92
    assert jpeg["enabled"] is True
    assert jpeg["test_strategy"] == "pillow-verify"

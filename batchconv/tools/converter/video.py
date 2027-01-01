from dataclasses import replace

from batchconv.formats import VIDEO_DEMUXERS, FormatProfile

PROFILES = (
    FormatProfile(
        "video_mp4_mpeg4_aac",
        "video",
        "MP4 · MPEG-4 Part 2 / AAC",
        "mp4",
        "video/mp4",
        tuple(VIDEO_DEMUXERS),
        "ffmpeg",
        ffmpeg_args=(
            "-map",
            "0:V:0",
            "-map",
            "0:a:0?",
            "-fps_mode",
            "passthrough",
            "-c:v",
            "mpeg4",
            "-q:v",
            "4",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
        ),
        muxer="mp4",
        required_encoders=("mpeg4", "aac"),
        required_decoders=("h264", "aac"),
        required_muxers=("mp4",),
        default_options=(("video_encoder", "mpeg4"), ("audio_encoder", "aac")),
    ),
    FormatProfile(
        "video_mp4_h264_aac",
        "video",
        "MP4 · H.264 / AAC",
        "mp4",
        "video/mp4",
        tuple(VIDEO_DEMUXERS),
        "ffmpeg",
        ffmpeg_args=(
            "-map",
            "0:V:0",
            "-map",
            "0:a:0?",
            "-fps_mode",
            "passthrough",
            "-enc_time_base:v",
            "demux",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
        ),
        muxer="mp4",
        required_encoders=("libx264", "aac"),
        required_decoders=("h264", "aac"),
        required_muxers=("mp4",),
        default_options=(("video_encoder", "libx264"), ("audio_encoder", "aac")),
    ),
    FormatProfile(
        "video_webm_vp9_opus",
        "video",
        "WebM · VP9 / Opus",
        "webm",
        "video/webm",
        tuple(VIDEO_DEMUXERS),
        "ffmpeg",
        ffmpeg_args=(
            "-map",
            "0:V:0",
            "-map",
            "0:a:0?",
            "-fps_mode",
            "passthrough",
            "-enc_time_base:v",
            "demux",
            "-c:v",
            "libvpx-vp9",
            "-crf",
            "32",
            "-b:v",
            "0",
            "-c:a",
            "libopus",
        ),
        muxer="webm",
        required_encoders=("libvpx-vp9", "libopus"),
        required_decoders=("h264", "aac"),
        required_muxers=("webm",),
        default_options=(("video_encoder", "libvpx-vp9"), ("audio_encoder", "libopus")),
    ),
)


def profiles(runtime) -> dict[str, FormatProfile]:
    inputs = tuple(ext for ext, demuxer in VIDEO_DEMUXERS.items() if demuxer in runtime.demuxers)
    if not runtime.ffmpeg_path or not inputs:
        return {}
    return {
        profile.profile_id: replace(profile, accepted_input_extensions=inputs)
        for profile in PROFILES
        if runtime.encoders.issuperset(profile.required_encoders)
        and runtime.decoders.issuperset(profile.required_decoders)
        and runtime.muxers.issuperset(profile.required_muxers)
    }

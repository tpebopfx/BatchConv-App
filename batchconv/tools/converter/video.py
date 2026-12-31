from batchconv.formats import VIDEO_DEMUXERS, FormatProfile


def profiles(runtime) -> dict[str, FormatProfile]:
    profiles = {}
    available_video_inputs = tuple(
        ext
        for ext, demuxer in VIDEO_DEMUXERS.items()
        if demuxer in runtime.demuxers and {"h264", "aac"}.issubset(runtime.decoders)
    )
    if runtime.ffmpeg_path and available_video_inputs and "mp4" in runtime.muxers:
        aac = "aac" if "aac" in runtime.encoders else None
        # MPEG-4 Part 2 is an FFmpeg-native encoder and does not require the
        # optional GPL/libx264 recipe. Advertise it when the actual runtime has it.
        if "mpeg4" in runtime.encoders and aac:
            profiles["video_mp4_mpeg4_aac"] = FormatProfile(
                "video_mp4_mpeg4_aac",
                "video",
                "MP4 · MPEG-4 Part 2 / AAC",
                "mp4",
                "video/mp4",
                available_video_inputs,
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
                    aac,
                    "-movflags",
                    "+faststart",
                ),
                muxer="mp4",
                required_encoders=("mpeg4", aac),
                required_decoders=("h264", "aac"),
                required_muxers=("mp4",),
                default_options=(("video_encoder", "mpeg4"), ("audio_encoder", aac)),
            )
        # The diagnostic recipe requests GPL x264. Advertise it only
        # when this running binary actually provides the encoder.
        h264 = "libx264" if "libx264" in runtime.encoders else None
        if h264 and aac:
            profiles["video_mp4_h264_aac"] = FormatProfile(
                "video_mp4_h264_aac",
                "video",
                "MP4 · H.264 / AAC",
                "mp4",
                "video/mp4",
                available_video_inputs,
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
                    h264,
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    aac,
                    "-movflags",
                    "+faststart",
                ),
                muxer="mp4",
                required_encoders=(h264, aac),
                required_decoders=("h264", "aac"),
                required_muxers=("mp4",),
                default_options=(("video_encoder", h264), ("audio_encoder", aac)),
            )
    if (
        runtime.ffmpeg_path
        and available_video_inputs
        and "webm" in runtime.muxers
        and {"libvpx-vp9", "libopus"}.issubset(runtime.encoders)
    ):
        profiles["video_webm_vp9_opus"] = FormatProfile(
            "video_webm_vp9_opus",
            "video",
            "WebM · VP9 / Opus",
            "webm",
            "video/webm",
            available_video_inputs,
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
        )
    return profiles

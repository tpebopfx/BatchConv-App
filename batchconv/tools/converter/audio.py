from batchconv.formats import AUDIO_DEMUXERS, AUDIO_INPUT_DECODERS, FormatProfile


def profiles(runtime) -> dict[str, FormatProfile]:
    profiles = {}
    available_audio_inputs = tuple(
        ext
        for ext, demuxer in AUDIO_DEMUXERS.items()
        if demuxer in runtime.demuxers and AUDIO_INPUT_DECODERS.get(ext, set()).intersection(runtime.decoders)
    )
    if runtime.ffmpeg_path and available_audio_inputs:
        audio_profiles = (
            ("audio_to_wav", "WAV · PCM 16-bit", "wav", "audio/wav", "pcm_s16le", "wav"),
            ("audio_to_flac", "FLAC", "flac", "audio/flac", "flac", "flac"),
            ("audio_to_aac", "AAC", "aac", "audio/aac", "aac", "adts"),
            ("audio_to_mp3", "MP3", "mp3", "audio/mpeg", "libmp3lame", "mp3"),
            ("audio_to_ogg_opus", "OGG · Opus", "ogg", "audio/ogg", "libopus", "ogg"),
        )
        for pid, label, extension, mime, encoder, muxer in audio_profiles:
            if encoder in runtime.encoders and muxer in runtime.muxers:
                profiles[pid] = FormatProfile(
                    pid,
                    "audio",
                    label,
                    extension,
                    mime,
                    available_audio_inputs,
                    "ffmpeg",
                    ffmpeg_args=("-map", "0:a:0", "-vn", "-c:a", encoder),
                    muxer=muxer,
                    required_encoders=(encoder,),
                    required_muxers=(muxer,),
                    default_options=(("audio_encoder", encoder), ("muxer", muxer)),
                )
    return profiles

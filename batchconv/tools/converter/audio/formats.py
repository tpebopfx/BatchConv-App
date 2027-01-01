from batchconv.media.profile import FormatProfile

AUDIO_DEMUXERS = {
    ".wav": "wav",
    ".mp3": "mp3",
    ".flac": "flac",
    ".aac": "aac",
    ".m4a": "mov",
    ".ogg": "ogg",
    ".opus": "ogg",
}
AUDIO_INPUT_DECODERS = {
    ".wav": {"pcm_s16le"},
    ".mp3": {"mp3", "mp3float"},
    ".flac": {"flac"},
    ".aac": {"aac"},
    ".m4a": {"aac"},
    ".ogg": {"vorbis", "opus"},
    ".opus": {"opus"},
}

_OUTPUTS = (
    ("audio_to_wav", "WAV · PCM 16-bit", "wav", "audio/wav", "pcm_s16le", "wav"),
    ("audio_to_flac", "FLAC", "flac", "audio/flac", "flac", "flac"),
    ("audio_to_aac", "AAC", "aac", "audio/aac", "aac", "adts"),
    ("audio_to_mp3", "MP3", "mp3", "audio/mpeg", "libmp3lame", "mp3"),
    ("audio_to_ogg_opus", "OGG · Opus", "ogg", "audio/ogg", "libopus", "ogg"),
)

PROFILES = tuple(
    FormatProfile(
        pid,
        "audio",
        label,
        extension,
        mime,
        tuple(AUDIO_DEMUXERS),
        "ffmpeg",
        ffmpeg_args=("-map", "0:a:0", "-vn", "-c:a", encoder),
        muxer=muxer,
        required_encoders=(encoder,),
        required_muxers=(muxer,),
        default_options=(("audio_encoder", encoder), ("muxer", muxer)),
    )
    for pid, label, extension, mime, encoder, muxer in _OUTPUTS
)

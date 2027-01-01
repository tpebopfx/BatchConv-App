from dataclasses import replace

from batchconv.formats import AUDIO_DEMUXERS, AUDIO_INPUT_DECODERS, FormatProfile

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


def profiles(runtime) -> dict[str, FormatProfile]:
    inputs = tuple(
        ext
        for ext, demuxer in AUDIO_DEMUXERS.items()
        if demuxer in runtime.demuxers and AUDIO_INPUT_DECODERS.get(ext, set()).intersection(runtime.decoders)
    )
    if not runtime.ffmpeg_path or not inputs:
        return {}
    return {
        profile.profile_id: replace(profile, accepted_input_extensions=inputs)
        for profile in PROFILES
        if runtime.encoders.issuperset(profile.required_encoders)
        and runtime.muxers.issuperset(profile.required_muxers)
    }

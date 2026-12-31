"""Compare trusted FFmpeg arguments and portable plans across two source trees.

Run the same script with PYTHONPATH pointing at each tree. No media or device required.
"""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from batchconv.encoder import build_colab_manifest, build_encoder_profile, build_target_size_commands
from batchconv.formats import FormatRegistry


def plans():
    formats = FormatRegistry(
        ffmpeg_path="/synthetic/ffmpeg",
        encoders={
            "libx264",
            "aac",
            "mpeg4",
            "ffv1",
            "flac",
            "pcm_s16le",
            "libmp3lame",
            "libopus",
            "libvpx-vp9",
        },
        decoders={"h264", "aac", "pcm_s16le", "mp3", "flac", "vorbis", "opus"},
        demuxers={"mov", "wav", "mp3", "flac", "aac", "ogg"},
        muxers={"wav", "mp3", "flac", "adts", "ogg", "mp4", "webm", "matroska"},
    )
    formats.ffmpeg_path = "ffmpeg"
    formats._profiles = formats._build_profiles()
    result = {profile.profile_id: asdict(profile) for profile in formats.all()}
    for mode in ("compatibility", "compress_quality", "compress_target", "remux", "lossless"):
        op = "encoder_" + mode
        for width, height in ((1306, 734), (1080, 1920)):
            options = {"target_size_bytes": 25000000} if mode == "compress_target" else {}
            analysis = {
                "name": "sample.mp4",
                "duration_seconds": 120.0,
                "size_bytes": 120000000,
                "video": {
                    "codec": "h264",
                    "width": width,
                    "height": height,
                    "index": 1,
                    "pixel_format": "yuv420p",
                    "avg_frame_rate": "2877/100",
                    "r_frame_rate": "2877/100",
                    "time_base": "1/90000",
                },
                "audio": [{"codec": "aac", "sample_fmt": "s16", "channels": 2, "sample_rate": 48000}],
            }
            profile, metadata = build_encoder_profile(formats, analysis, op, options)
            data = {
                "profile": asdict(profile),
                "plan": metadata,
                "manifest": build_colab_manifest("sample.mp4", 120000000, op, options, "0" * 64),
            }
            if mode == "compress_target":
                data["passes"] = build_target_size_commands(
                    "ffmpeg", Path("sample.mp4"), Path("result.part"), Path("passlog"), profile
                )
            result[f"{op}_{width}x{height}"] = data
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            {
                key: hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
                for key, value in plans().items()
            },
            sort_keys=True,
            indent=2,
        )
    )

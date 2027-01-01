"""Run the same script with PYTHONPATH set to either source tree, then diff stdout."""

import hashlib
import json
import random
from collections import Counter
from dataclasses import asdict
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from batchconv.encoder import EncoderError, build_encoder_profile, build_target_size_commands
from batchconv.formats import FormatRegistry
from batchconv.handoff import PROFILES


def digest(data):
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def inventories():
    randomizer = random.Random(20270101)
    inventory = {
        "encoders": "libx264 mpeg4 aac libvpx-vp9 libopus pcm_s16le flac libmp3lame",
        "decoders": "h264 aac pcm_s16le mp3 mp3float flac vorbis opus",
        "demuxers": "mov wav mp3 flac aac ogg",
        "muxers": "mp4 webm wav flac adts mp3 ogg",
    }
    rows = []
    with patch(
        "batchconv.formats.detect_ffmpeg_capabilities", lambda path: (path, set(), set(), set(), set())
    ):
        for i in range(512):
            opts = {
                key: {word for word in words.split() if i == 0 or (i > 1 and randomizer.randrange(4) > 0)}
                for key, words in inventory.items()
            }
            runtime = FormatRegistry(ffmpeg_path="fixture" if i % 17 != 1 else None, **opts)
            rows.append(runtime.public_payload())
    return digest([rows, PROFILES])


def cases():
    codecs = ("libx264 aac ffv1 flac", "mpeg4 aac", "libx264", "aac")
    modes = ("compress_target", "compress_quality", "compatibility", "remux", "lossless", "advanced")
    inputs = (
        "silent",
        "multi",
        "hdr",
        "short_budget",
        "unknown_duration",
        "rotated",
        "missing_format",
        "missing_muxer",
    )
    settings = [
        {},
        {"speed_preset": "fastest", "quality_preset": "maximum", "preserve_metadata": False},
        {"resolution": "480p", "fps": 25, "quality_preset": "smaller", "hdr_to_sdr": True},
        {"resolution": "source", "fps": "source", "quality_preset": "balanced", "audio_bitrate": 96000},
    ]
    for codec, mode, variant, opts in product(codecs, modes, inputs, settings):
        runtime = SimpleNamespace(
            ffmpeg_path="fixture",
            encoders=set(codec.split()),
            muxers=set() if variant == "missing_muxer" else {"matroska", "mp4"},
        )
        video = {
            "width": 1307,
            "height": 735,
            "index": 2,
            "pixel_format": "yuv420p",
            "avg_frame_rate": "2877/100",
            "r_frame_rate": "2877/100",
            "time_base": "1/90000",
        }
        analysis = {
            "name": "clip.mkv",
            "duration_seconds": 120.0,
            "video": video,
            "audio": [] if variant == "silent" else [{"sample_fmt": "s16"}],
        }
        if variant == "multi":
            analysis["subtitle_count"] = 2
            analysis["audio"].append({"sample_fmt": "fltp"})
            video["bit_depth"] = 10
        elif variant == "rotated":
            video.update(rotation=90, display_width=735, display_height=1307)
        elif variant == "unknown_duration":
            analysis.pop("duration_seconds")
        elif variant == "missing_format":
            video.pop("pixel_format")
        elif variant == "hdr":
            video["is_hdr"] = True
        options = dict(opts)
        if mode == "compress_target":
            options["target_size_bytes"] = 1_000_000 if variant == "short_budget" else 11_000_000
        yield runtime, analysis, "encoder_" + mode, options


def encoder_results():
    counts = Counter()
    rows = []
    with patch("batchconv.encoder.detect_encoder_filters", return_value={"zscale", "tonemap"}):
        for runtime, analysis, mode, options in cases():
            try:
                profile, meta = build_encoder_profile(runtime, analysis, mode, options)
            except EncoderError as exc:
                counts[exc.code] += 1
                rows.append([exc.code, exc.detail])
            else:
                counts["accepted"] += 1
                passes = None
                if mode == "encoder_compress_target":
                    passes = build_target_size_commands(
                        "ffmpeg", Path("clip.mkv"), Path("out.part"), Path("log"), profile
                    )
                rows.append([asdict(profile), meta, passes])
    return {"cases": len(rows), "counts": counts, "digest": digest(rows)}


if __name__ == "__main__":
    print(json.dumps({"inventories": inventories(), "encoder": encoder_results()}, sort_keys=True, indent=2))

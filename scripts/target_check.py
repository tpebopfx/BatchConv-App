"""QA-085. Generate a reproducible 120 MB source, run two passes and verify the reported deviation."""

import hashlib
import json
import random
import subprocess
import tempfile
from pathlib import Path

from batchconv.encoder import build_colab_manifest
from colab.encoder_worker import run_encoder


def exercise(directory):
    source = directory / "reference.avi"
    random_pixels = random.Random(85)
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pixel_format",
        "yuv420p",
        "-video_size",
        "800x500",
        "-framerate",
        "25",
        "-i",
        "pipe:0",
        "-c:v",
        "copy",
        str(source),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        with proc.stdin as dest:
            for _ in range(200):
                dest.write(random_pixels.randbytes(600000))
        assert proc.wait(timeout=60) == 0
    size = source.stat().st_size
    assert 120_000_000 <= size < 120_100_000
    with source.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return [measure(source, directory, size, sha, preset) for preset in ("fastest", "balanced")]


def measure(source, directory, size, sha, preset):
    target = 25_000_000
    manifest = build_colab_manifest(
        source.name,
        size,
        "encoder_compress_target",
        {"target_size_bytes": target, "speed_preset": preset},
        sha,
    )
    result = run_encoder(manifest, source, directory / "output")
    actual = Path(result["output_path"]).stat().st_size
    deviation = round((actual - target) * 100 / target, 2)
    assert result["target_deviation_percent"] == deviation
    assert result["output_bytes"] == actual and result["output"]["codec"] == "h264"
    outside_tolerance = abs(actual - target) > target // 20
    assert any("differs from the target" in s for s in result["warnings"]) == outside_tolerance
    return {
        "scenario": "QA-085",
        "preset": preset,
        "input_bytes": size,
        "input_sha256": sha,
        "resolution": "800x500",
        "fps": 25,
        "duration_s": 8,
        "audio": False,
        "target_bytes": target,
        "actual_bytes": actual,
        "target_deviation_percent": deviation,
        "outside_tolerance": outside_tolerance,
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        report = exercise(Path(temp))
    print(json.dumps(report, sort_keys=True))

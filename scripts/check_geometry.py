"""Opt-in regression for unusual resolutions. Run with python -m scripts.check_geometry."""

import argparse
import json
import subprocess
import tempfile
import time
from fractions import Fraction
from pathlib import Path
from random import Random

from batchconv.api import create_app
from batchconv.encoder import EncoderError, output_dimensions, resolution_box
from batchconv.settings import Settings
from scripts.stress_encoder import digest

# Include sizes on both sides of encoder alignment and the UI's resolution boundaries.
CASES = [
    (1306, 734, "source"),
    (1306, 734, "720p"),
    (1280, 734, "720p"),
    (1366, 734, "720p"),
    (1365, 734, "source"),
    (734, 1306, "720p"),
    (734, 734, "720p"),
    (734, 413, "360p"),
    (1279, 719, "1080p"),
    (1281, 721, "720p"),
    (1280, 719, "720p"),
    (1279, 720, "720p"),
    (735, 1299, "1080p"),
    (1367, 767, "1080p"),
    (1366, 768, "720p"),
    (853, 479, "720p"),
    (855, 481, "480p"),
    (854, 482, "480p"),
    (641, 361, "360p"),
    (639, 359, "360p"),
    (1919, 1079, "1080p"),
    (1921, 1081, "1080p"),
    (1920, 1081, "1080p"),
    (1081, 1919, "720p"),
    (1001, 1001, "source"),
    (1081, 1081, "1080p"),
    (1025, 1023, "720p"),
    (997, 613, "480p"),
    (1441, 1081, "1080p"),
    (1481, 319, "720p"),
    (319, 1481, "720p"),
    (710, 181, "360p"),
    (2561, 1439, "1440p"),
    (3841, 2161, "2160p"),
    (1919, 799, "720p"),
    (3440, 1440, "1080p"),
    (2560, 1080, "1080p"),
    (2400, 1080, "720p"),
    (1080, 2340, "1080p"),
    (1440, 3120, "720p"),
    (4096, 256, "1080p"),
    (256, 4096, "1080p"),
    (7680, 320, "720p"),
    (128, 7680, "360p"),
    (4096, 2, "source"),
    (4096, 2, "1080p"),
    (2, 4096, "720p"),
    (1920, 3, "source"),
    (5, 3196, "720p"),
    (3196, 5, "1080p"),
    (2, 2, "source"),
    (3, 3, "1080p"),
    (17, 13, "source"),
    (15, 16, "480p"),
    (16, 17, "720p"),
    (1, 734, "source"),
    (734, 1, "1080p"),
]
PRESETS = ("source", "2160p", "1440p", "1080p", "720p", "480p", "360p")


def sweep():
    rng = Random(734)
    points = {(rng.randint(2, 8192), rng.randint(2, 4320)) for _ in range(14000)}
    edges = (
        2,
        3,
        5,
        90,
        180,
        181,
        198,
        200,
        321,
        479,
        480,
        481,
        640,
        853,
        854,
        855,
        1079,
        1080,
        1081,
        1279,
        1280,
        1281,
        1919,
        1920,
        1921,
        2048,
        2340,
        2559,
        2560,
        2561,
        3839,
        3840,
        3841,
        7680,
    )
    points.update((w, h) for w in edges for h in range(2, 225))
    centers = [
        (640, 360),
        (854, 480),
        (1280, 720),
        (1306, 734),
        (1920, 1080),
        (2560, 1440),
        (3840, 2160),
        (7680, 4320),
        (1024, 1024),
        (1440, 1440),
    ]
    points.update((x + i, y + j) for x, y in centers for i in range(-12, 13) for j in range(-12, 13))
    points.update((x, y) for x in range(2, 81) for y in range(2, 81))
    excluded = 0
    peak = 0.0
    for w, h in sorted(points):
        prev = (w, h)
        for preset in PRESETS:
            cw, ch = resolution_box(preset, w, h) or (w, h)
            try:
                a, b = output_dimensions(preset, w, h)
            except EncoderError as exc:
                assert preset != "source" and exc.code == "invalid_dimensions"
                # Even the smallest legal short side would require exceeding the long limit.
                assert max(cw, ch) * min(w, h) < 2 * max(w, h)
                excluded += 1
                continue
            assert output_dimensions(preset, h, w) == (b, a)
            assert 2 <= a <= min(prev[0], cw) and 2 <= b <= min(prev[1], ch) and a % 2 == b % 2 == 0, (
                w,
                h,
                preset,
                a,
                b,
            )
            prev = (a, b)
            error = abs(a * h - b * w) / min(a * h, b * w)
            assert error <= 0.005 or (max(a, b) < 202 and abs(a * h - b * w) <= min(w, h)), (
                w,
                h,
                preset,
                a,
                b,
            )
            if max(a, b) >= 202:
                peak = max(peak, error)
    return dict(
        sizes=len(points),
        combinations=len(points) * len(PRESETS),
        infeasible=excluded,
        max_dar_error_percent_over_201=100 * peak,
    )


def make_clip(path, w, h, *, sar="1/1", rotate=0, mp4=False):
    # RGB testsrc plus 4:4:4 prevents FFmpeg from silently truncating odd dimensions.
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc=s={w}x{h}:r=5:d=1",
        "-vf",
        "setsar=" + sar,
        "-pix_fmt",
        "yuv444p",
        "-threads",
        "1",
    ]
    args += ["-c:v", "libx264", "-preset", "ultrafast"] if mp4 else ["-c:v", "ffv1"]
    initial = path.with_name("turn.mp4") if rotate else path
    subprocess.run([*args, str(initial)], check=True, timeout=60)
    if rotate:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-display_rotation:v:0",
                str(rotate),
                "-i",
                str(initial),
                "-c",
                "copy",
                str(path),
            ],
            check=True,
            timeout=30,
        )


def inspect_clip(client, folder, w, h, preset, mode="encoder_compatibility", sar="1/1", rotate=0, mp4=False):
    source = folder / ("clip.mp4" if mp4 else "clip.mkv")
    make_clip(source, w, h, sar=sar, rotate=rotate, mp4=mp4)
    before = digest(source)
    row = dict(input=[w, h], preset=preset, mode=mode, sar=sar, rotation=rotate, container=source.suffix[1:])
    with source.open("rb") as stream:
        reply = client.post("/api/encoder/analyze", data={"file": (stream, source.name)})
    if min(w, h) < 2:
        assert reply.status_code == 415 and reply.json["error"] == "invalid_dimensions"
        return dict(row, outcome="rejected_input")
    assert reply.status_code == 200, reply.json
    data = reply.json
    video = data["analysis"]["video"]
    assert (video["width"], video["height"]) == (w, h) and video["rotation"] == rotate % 360
    assert Fraction(video["sample_aspect_ratio"].replace(":", "/")) == Fraction(sar)
    options = {"resolution": preset, "speed_preset": "fastest"}
    if mode == "encoder_compress_target":
        options["target_size_bytes"] = 1_000_000
    request = {k: data[k] for k in ("input_id", "original_name")}
    job = client.post("/api/encoder/jobs", json={**request, "job_type": mode, "options": options})
    if max(w, h) == 4096 and min(w, h) == 2 and preset != "source":
        assert job.status_code == 400 and job.json["error"] == "invalid_dimensions"
        assert preset not in data["resolutions"]
        return dict(row, outcome="rejected_preset")
    assert job.status_code == 202, job.json
    url = "/api/jobs/" + job.json["job_id"]
    end = time.monotonic() + 120
    while time.monotonic() < end:
        state = client.get(url).json
        if state["status"] in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.1)
    assert state["status"] == "completed", state.get("error_code")
    reply = client.get(url + "/result")
    assert reply.status_code == 200
    target = folder / "result.bin"
    target.write_bytes(reply.data)
    reply.close()
    assert before == digest(source)
    (stream,) = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(target)],
            timeout=60,
        )
    )["streams"]
    assert int(stream["nb_read_frames"]) == 5
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(target), "-f", "null", "-"],
        check=True,
        timeout=60,
    )
    a, b = stream["width"], stream["height"]
    if mode in {"encoder_remux", "encoder_lossless"}:
        assert (a, b) == (w, h) and stream["pix_fmt"] == "yuv444p"
        return dict(row, outcome="preserved", output=[a, b])
    plan = job.json["plan"]["options"]
    assert [a, b] == [plan["output_width"], plan["output_height"]]
    choices = data["resolutions"]
    if preset in choices:
        assert [a, b] == choices[preset]
    elif preset in ("1440p", "2160p"):
        assert (a, b) == output_dimensions(preset, video["display_width"], video["display_height"])
    else:
        # The UI intentionally removes duplicate dimensions, keeping the first label.
        assert [a, b] in choices.values()
    assert len({tuple(size) for size in choices.values()}) == len(choices)
    assert (
        stream["codec_name"] == "h264"
        and stream["pix_fmt"] == "yuv420p"
        and stream["sample_aspect_ratio"] == "1:1"
    )
    assert not a % 2 and not b % 2 and a <= video["display_width"] and b <= video["display_height"]
    aspect = Fraction(w, h) * Fraction(sar)
    if rotate % 180:
        aspect = 1 / aspect
    error = abs(float(Fraction(a, b) / aspect) - 1)
    assert error <= 0.005 or (max(a, b) < 202 and abs(a - b * aspect) <= min(1, aspect))
    return dict(row, outcome="encoded", output=[a, b], dar_error_percent=round(error * 100, 5))


def run():
    cases = list(CASES)
    cases.extend(
        [
            (1367, 767, "720p", "encoder_compress_target"),
            (1305, 735, "source", "encoder_compress_quality"),
            (1305, 735, "source", "encoder_lossless"),
            (1305, 735, "source", "encoder_remux"),
            (1307, 735, "720p", "encoder_compatibility", "1/1", -90, True),
            (1307, 735, "source", "encoder_compatibility", "1/1", 90, True),
            (1365, 733, "480p", "encoder_compatibility", "1/1", 180, True),
            (721, 577, "source", "encoder_compatibility", "16/15", 0, True),
            (1441, 1081, "480p", "encoder_compatibility", "4/3", 90, True),
            (1921, 809, "720p", "encoder_compatibility", "8/9", 0, True),
        ]
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        config = Settings(data_dir=root / "data")
        app = create_app(config, api_token="test-only")
        app.config.update(LOCAL_HOST="localhost", LOCAL_ORIGIN="http://localhost")
        try:
            with app.test_client() as client:
                client.environ_base["HTTP_X_APP_TOKEN"] = "test-only"
                for case in cases:
                    with tempfile.TemporaryDirectory(dir=root) as directory:
                        try:
                            result = inspect_clip(client, Path(directory), *case)
                        except Exception as exc:
                            raise RuntimeError(f"Unexpected result for {case}") from exc
                        assert not list(config.work_dir.iterdir())
                        print(json.dumps(result), flush=True)
        finally:
            app.extensions["batchconv_manager"].close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--math-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(sweep()), flush=True)
    if not args.math_only:
        run()

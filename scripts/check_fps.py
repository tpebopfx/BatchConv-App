"""Exercise frame-rate metadata and real presentation timestamps through both application paths."""

import json
import subprocess
import tempfile
import time
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

from batchconv.api import create_app
from batchconv.settings import Settings
from scripts.stress_encoder import digest

RATES = (
    "2877/100",
    "125/8",
    "1/2",
    "1001/100",
    "23999/1000",
    "24000/1001",
    "25001/1000",
    "277777/10000",
    "2877123/100000",
    "30000/1001",
    "30/1",
    "314159/10000",
    "48000/1001",
    "60000/1001",
    "120000/1001",
    "144/1",
    "vfr",
    "jitter",
)
CONVERTER = "video_mp4_h264_aac"
ENCODER = "encoder_compatibility"


def make_source(path, rate, size="320x180", audio="aac"):
    variable = rate in {"vfr", "jitter"}
    base = "30000/1001" if variable else rate
    duration = "8" if rate == "1/2" else "2"
    args = [
        "ffmpeg",
        "-nostdin",
        "-y",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=s={size}:r={base}:d={duration}",
        "-f",
        "lavfi",
        "-i",
        f"sine=r=48000:d={duration}",
    ]
    if not variable:
        # lavfi may approximate a requested high-denominator rate. Pin the
        # encoder tick before validating the generated MP4 with ffprobe.
        fps = Fraction(rate)
        args.extend(["-enc_time_base:v", f"{fps.denominator}:{fps.numerator}", "-fps_mode", "passthrough"])
    if variable:
        pattern = (
            r"select=not(eq(mod(n\,5)\,3))"
            if rate == "vfr"
            else r"settb=1/90000,setpts=PTS+floor(N/3)*450+mod(N\,4)*42"
        )
        args.extend(["-vf", pattern, "-enc_time_base:v", "1:90000", "-fps_mode", "passthrough"])
    subprocess.run(
        [*args, "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-c:a", audio, str(path)],
        check=True,
        timeout=90,
    )


def inspect(path):
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_packets",
                "-show_entries",
                "packet=pts,stream_index:stream=index,codec_type,time_base,avg_frame_rate,r_frame_rate",
                "-of",
                "json",
                str(path),
            ],
            timeout=60,
        )
    )
    (video,) = (s for s in probe["streams"] if s["codec_type"] == "video")
    assert any(s["codec_type"] == "audio" for s in probe["streams"])
    tick = Fraction(video["time_base"])
    times = sorted(int(p["pts"]) * tick for p in probe["packets"] if p["stream_index"] == video["index"])
    assert times and len(set(times)) == len(times)
    return video, times


def check(client, source, rate, mode, policy="source"):
    before = digest(source)
    src, times = inspect(source)
    variable = rate in {"vfr", "jitter"}
    if variable:
        assert len({b - a for a, b in pairwise(times)}) > 1
    else:
        assert Fraction(src["avg_frame_rate"]) == Fraction(rate)
    with source.open("rb") as stream:
        analysis = client.post("/api/encoder/analyze", data={"file": (stream, source.name)})
    assert analysis.status_code == 200, analysis.json
    data = analysis.json
    video = data["analysis"]["video"]
    for key in ("avg_frame_rate", "r_frame_rate"):
        assert Fraction(video[key]) == Fraction(src[key])
    if mode.startswith("video_"):
        result = client.post(
            "/api/jobs/import",
            json={
                "import_id": data["input_id"],
                "original_name": source.name,
                "profile_id": mode,
                "retain": True,
            },
        )
    else:
        options = (
            {}
            if mode in {"encoder_remux", "encoder_lossless"}
            else {"resolution": "source", "fps": policy, "speed_preset": "fastest"}
        )
        if mode == "encoder_compress_target":
            options["target_size_bytes"] = 1_000_000
        result = client.post(
            "/api/encoder/jobs",
            json={
                "input_id": data["input_id"],
                "original_name": source.name,
                "job_type": mode,
                "options": options,
            },
        )
    assert result.status_code == 202, result.json
    url = "/api/jobs/" + result.json["job_id"]
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        job = client.get(url).json
        if job["status"] in {"failed", "cancelled", "completed"}:
            break
        time.sleep(0.1)
    assert job["status"] == "completed", job.get("error_code")
    out = source.with_name("result.bin")
    reply = client.get(url + "/result")
    assert reply.status_code == 200
    out.write_bytes(reply.data)
    reply.close()
    dst, actual = inspect(out)
    for label, stream in (("input", src), ("output", dst)):
        for key in ("avg_frame_rate", "r_frame_rate"):
            assert Fraction(job["result_metadata"][label][key]) == Fraction(stream[key])
    row = dict(
        source=rate,
        profile=mode,
        fps=policy,
        avg_in=src["avg_frame_rate"],
        nominal_in=src["r_frame_rate"],
        avg_out=dst["avg_frame_rate"],
        frames_in=len(times),
        frames_out=len(actual),
    )
    if policy == "source":
        assert len(times) == len(actual), row
        drift = max(abs(x - y) for x, y in zip(times, actual, strict=True))
        row["max_pts_error_us"] = float(drift * 1_000_000)
        # Matroska and WebM timestamps use millisecond ticks.
        millis = mode in {"encoder_remux", "encoder_lossless", "video_webm_vp9_opus"}
        assert drift <= (Fraction(1, 1000) if millis else 0), row
        if not variable and not millis:
            assert Fraction(dst["avg_frame_rate"]) == Fraction(rate), row
    else:
        assert Fraction(dst["avg_frame_rate"]) == policy, row
        assert all(b - a == Fraction(1, policy) for a, b in pairwise(actual))
    # A coarse null muxer clock can merge distinct VFR timestamps in the verification
    # itself. Keep microsecond precision and treat every error line as a failure.
    decoded = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            "-i",
            str(out),
            "-fps_mode:v",
            "passthrough",
            "-enc_time_base:v",
            "1:1000000",
            "-f",
            "null",
            "-",
        ],
        check=True,
        timeout=60,
        stderr=subprocess.PIPE,
    )
    assert not decoded.stderr.strip(), decoded.stderr
    assert digest(source) == before
    assert client.delete("/api/imports/" + data["input_id"]).status_code == 200
    return row


def run():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "source.mp4"
        cfg = Settings(data_dir=folder / "data")
        app = create_app(cfg, api_token="test-only")
        app.config.update(LOCAL_HOST="localhost", LOCAL_ORIGIN="http://localhost")
        try:
            with app.test_client() as client:
                client.environ_base["HTTP_X_APP_TOKEN"] = "test-only"
                for rate in RATES:
                    make_source(source, rate)
                    cases = [(CONVERTER, "source"), (ENCODER, "source")]
                    if rate in {"2877/100", "30000/1001", "2877123/100000", "120000/1001", "jitter"}:
                        cases += [("video_mp4_mpeg4_aac", "source"), ("video_webm_vp9_opus", "source")]
                    strict = folder / "integer.mp4"
                    if rate in {"2877/100", "jitter"}:
                        # Strict FFV1/FLAC expects integer audio. AAC decodes to floating point.
                        make_source(strict, rate, audio="alac")
                        cases.extend(
                            (mode, "source")
                            for mode in (
                                "encoder_lossless",
                                "encoder_remux",
                                "encoder_compress_quality",
                                "encoder_compress_target",
                            )
                        )
                    if rate == "2877/100":
                        cases.extend((ENCODER, fps) for fps in (24, 25, 30, 50, 60))
                    for mode, policy in cases:
                        try:
                            clip = strict if mode in {"encoder_remux", "encoder_lossless"} else source
                            row = check(client, clip, rate, mode, policy)
                            assert not list(cfg.work_dir.iterdir())
                        except Exception as exc:
                            raise RuntimeError(f"Failed {rate}, {mode}, {policy}") from exc
                        print(json.dumps(row), flush=True)
        finally:
            app.extensions["batchconv_manager"].close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    run()

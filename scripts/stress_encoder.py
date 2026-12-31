"""Opt-in Linux encoder soak test with deterministic generated inputs and no uploads."""

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

from batchconv.api import create_app
from batchconv.settings import Settings

# Name, source geometry, FPS, duration, output box, two-pass quota, variable frame intervals.
CASES = {
    "long": ("320x180", 12, 1800, "source", 0, True),
    "fullhd": ("1920x1080", 30, 45, "720p", 12_000_000, False),
    "uhd": ("3840x2160", 24, 6, "1080p", 0, False),
    "portrait": ("1080x1920", 30, 12, "480p", 0, True),
}


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def timestamps(path):
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_packets",
            "-show_entries",
            "packet=pts_time",
            "-of",
            "csv=p=0",
            str(path),
        ],
        timeout=180,
    )
    return sorted(round(float(line.split(b",")[0]) * 1_000_000) for line in out.splitlines() if line.strip())


def run_case(name, root):
    size, fps, duration, preset, target, variable = CASES[name]
    source = root / "test.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=s={size}:r={fps}:d={duration}",
            "-f",
            "lavfi",
            "-i",
            f"aevalsrc=if(lt(mod(t\\,1)\\,0.025)\\,0.5*sin(2*PI*700*t)\\,0):s=48000:d={duration}",
            "-vf",
            r"select=not(eq(mod(n\,5)\,3))" if variable else "null",
            "-fps_mode",
            "passthrough",
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-c:a",
            "aac",
            str(source),
        ],
        check=True,
        timeout=1800,
    )
    before = digest(source)
    settings = Settings(data_dir=root / "data")
    app = create_app(settings, api_token="test-only")
    app.config.update(LOCAL_HOST="localhost", LOCAL_ORIGIN="http://localhost")
    manager = app.extensions["batchconv_manager"]
    start = time.monotonic()
    peak = 0
    try:
        with app.test_client() as c:
            c.environ_base["HTTP_X_APP_TOKEN"] = "test-only"
            with source.open("rb") as src:
                analysis = c.post("/api/encoder/analyze", data={"file": (src, source.name)})
            assert analysis.status_code == 200, analysis.json
            data = analysis.json
            expected = data["resolutions"][preset]
            options = {"resolution": preset, "speed_preset": "fastest"}
            if target:
                options["target_size_bytes"] = target
            job = c.post(
                "/api/encoder/jobs",
                json={
                    "input_id": data["input_id"],
                    "original_name": source.name,
                    "job_type": "encoder_compress_target" if target else "encoder_compatibility",
                    "options": options,
                },
            )
            assert job.status_code == 202, job.json
            jid = job.json["job_id"]
            phases = set()
            while time.monotonic() - start < 3600:
                status = c.get("/api/jobs/" + jid).json
                phases.add(status["stage"])
                if status["status"] in {"completed", "failed", "cancelled"}:
                    break
                with manager._lock:
                    proc = manager._jobs[jid].get("process")
                if proc:
                    try:
                        for line in Path(f"/proc/{proc.pid}/status").read_text().splitlines():
                            if line.startswith("VmHWM:"):
                                peak = max(peak, int(line.split()[1]))
                    except (FileNotFoundError, ProcessLookupError):
                        pass
                time.sleep(0.2)
            elapsed = round(time.monotonic() - start, 2)
            assert status["status"] == "completed", status.get("error_code")
            assert digest(source) == before and not list(settings.work_dir.iterdir())
            output = next(settings.result_dir.iterdir())
            streams = json.loads(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(output)], timeout=60
                )
            )["streams"]
            v, a = streams
            assert v["codec_name"] == "h264" and a["codec_name"] == "aac"
            assert [v["width"], v["height"]] == expected
            src_pts, dst_pts = timestamps(source), timestamps(output)
            assert src_pts and len(src_pts) == len(dst_pts)
            if variable:
                assert len({round((y - x) / 1000) for x, y in zip(src_pts, src_pts[1:], strict=False)}) > 1
            deviation = max(abs(x - y) for x, y in zip(src_pts, dst_pts, strict=True))
            assert deviation <= 1001, deviation
            drift = round(abs(float(v["duration"]) - float(a["duration"])), 6)
            assert drift <= max(0.1, 2 / fps), drift
            assert abs(float(a["duration"]) - duration) < 0.1
            actual = output.stat().st_size
            delta = None
            if target:
                report = status["result_metadata"]
                delta = round((actual - target) * 100 / target, 2)
                assert report["target_deviation_percent"] == delta
                outside_tolerance = abs(actual - target) > target // 20
                assert any("differs from the target" in w for w in report["warnings"]) == outside_tolerance
            return dict(
                case=name,
                target_deviation_percent=delta,
                input_bytes=source.stat().st_size,
                output_bytes=output.stat().st_size,
                target_bytes=target or None,
                dimensions=expected,
                media_seconds=duration,
                elapsed_seconds=elapsed,
                frames=len(src_pts),
                max_pts_difference_us=deviation,
                stream_duration_difference_s=drift,
                sampled_child_peak_kib=peak or None,
                observed_phases=sorted(phases),
            )
    finally:
        manager.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    for name in args.case or CASES:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(run_case(name, Path(tmp)), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()

"""Reproduce the S0 Linux comparison with synthetic fixtures. Run from the repository root."""

import hashlib
import io
import json
import os
import re
import resource
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from fractions import Fraction
from pathlib import Path

RATE = Fraction(2877, 100)
FRAMES = 58


def sha(data):
    return hashlib.sha256(data).hexdigest()


def geometry(data):
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_streams",
                "-show_packets",
                "-show_entries",
                "packet=stream_index,pts:stream=index,codec_type,width,height,avg_frame_rate,time_base",
                "pipe:0",
            ],
            input=data,
            timeout=30,
        )
    )
    v, a = probe["streams"]
    assert (v["codec_type"], a["codec_type"]) == ("video", "audio")
    pts = sorted(
        int(p["pts"]) * Fraction(v["time_base"]) for p in probe["packets"] if p["stream_index"] == v["index"]
    )
    assert pts == [i / RATE for i in range(FRAMES)]
    assert Fraction(v["avg_frame_rate"]) == RATE
    return dict(
        width=v["width"],
        height=v["height"],
        fps=str(RATE),
        packets=len(pts),
        streams=2,
        timestamp_sha256=sha(json.dumps(list(map(str, pts))).encode()),
    )


def signature(response):
    result = dict(code=response.status_code, mime=response.mimetype)
    if response.is_json:
        result["fields"] = sorted(response.json)
    assert response.headers["Cache-Control"] == "no-store"
    assert "connect-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    return result


def routes(app):
    table = {}
    client = app.test_client()
    for item in app.url_map.iter_rules():
        if not item.rule.startswith("/api/"):
            continue
        (method,) = item.methods - {"HEAD", "OPTIONS"}
        uri = re.sub(r"<[^>]+>", "0" * 32, item.rule)
        res = client.open(uri, method=method)
        key = method + " " + item.rule
        table[key] = signature(res)
        if uri not in {"/api/health", "/api/dev-config"}:
            assert res.status_code == 401 and res.json == {"error": "unauthorized"}
            for header in ({"Origin": "https://invalid.example"}, {"Host": "invalid.example"}):
                res = client.open(uri, method=method, headers=header)
                assert res.status_code == 403
        else:
            assert res.status_code == 200
    assert len(table) == 21
    return table


def sample(movie):
    events = []

    def observe(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
            events.append(event)
            raise RuntimeError("Unexpected Python socket operation")

    sys.addaudithook(observe)
    with tempfile.TemporaryDirectory() as root:
        started = time.perf_counter()
        from PIL import Image

        from batchconv.api import create_app
        from batchconv.settings import Settings

        app = create_app(Settings.for_desktop(Path(root)))
        client = app.test_client()
        assert client.get("/api/health").json["status"] == "ok"
        startup = time.perf_counter() - started
        try:
            table = routes(app)
            client.environ_base["HTTP_X_APP_TOKEN"] = app.config["APP_TOKEN"]
            responses = {}

            def check(name, resp, status=200):
                assert resp.status_code == status, (name, resp.status_code)
                responses[name] = signature(resp)
                return resp.json if resp.mimetype == "application/json" else resp.data

            def finish(job, kind):
                url = "/api/jobs/" + job["job_id"]
                deadline = time.monotonic() + 90
                while time.monotonic() < deadline:
                    resp = client.get(url)
                    assert resp.status_code == 200
                    if resp.json["status"] in ("failed", "cancelled", "completed"):
                        state = check(kind + "-status", resp)
                        assert state["status"] == "completed" and state["provider"] == "local"
                        assert state["progress"] == 100
                        return check(kind + "-result", client.get(url + "/result"))
                    time.sleep(0.02)
                raise TimeoutError(kind)

            check("formats", client.get("/api/formats"))
            caps = check("capabilities", client.get("/api/encoder/capabilities"))
            assert set(caps["compute_providers"]) == {"local", "colab_notebook"}
            buf = io.BytesIO()
            Image.new("RGB", (320, 180), "#136b72").save(buf, "PNG")
            png = buf.getvalue()
            before = time.perf_counter()
            job = check(
                "convert",
                client.post(
                    "/api/jobs", data={"file": (io.BytesIO(png), "a.png"), "profile_id": "image_to_jpeg"}
                ),
                202,
            )
            jpeg = finish(job, "image")
            images = time.perf_counter() - before
            with Image.open(io.BytesIO(jpeg)) as image:
                image.load()
                assert image.size == (320, 180) and image.format == "JPEG"
            clip = movie.read_bytes()
            source = check(
                "analysis",
                client.post("/api/encoder/analyze", data={"file": (io.BytesIO(clip), "sample.mp4")}),
            )
            args = dict(
                input_id=source["input_id"],
                original_name=source["original_name"],
                job_type="encoder_compatibility",
                options={"resolution": "720p", "fps": "source"},
            )
            one = check("handoff-v1", client.post("/api/encoder/colab-manifest", json=args))
            two = check(
                "handoff-v2",
                client.post(
                    "/api/handoffs/colab",
                    data={
                        "request": json.dumps({"locale": "ru", "items": [{"profile_id": "image_to_jpeg"}]}),
                        "0": (io.BytesIO(png), "a.png"),
                    },
                ),
            )
            assert one["manifest"]["schema_version"] == 1 and two["manifest"]["schema_version"] == 2
            assert one["manifest"]["source"]["sha256"] == sha(clip)
            assert two["manifest"]["items"][0]["source"]["sha256"] == sha(png)
            assert (
                one["notebook_sha256"]
                == two["notebook_sha256"]
                == sha(Path("colab/BatchConv_Encoder.ipynb").read_bytes())
            )
            before = time.perf_counter()
            encode = check("encoder", client.post("/api/encoder/jobs", json=args), 202)
            output = finish(encode, "video")
            seconds = time.perf_counter() - before
            worker = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            assert movie.read_bytes() == clip
            assert not any((Path(root) / "work").iterdir())
            nbytes = sum(p.stat().st_size for p in Path(root).rglob("*") if p.is_file())
            metrics = dict(
                startup_ms=startup * 1000,
                image_ms=images * 1000,
                encode_s=seconds,
                fps=FRAMES / seconds,
                python_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                max_child_maxrss_kib=worker,
                remaining_bytes=nbytes,
            )
            # Check the remaining routes after sampling the resource counters.
            ident = source["input_id"]
            second = check(
                "analysis-import",
                client.post(
                    "/api/encoder/analyze/import",
                    json={"import_id": ident, "original_name": source["original_name"]},
                ),
            )
            assert second["input_id"] == ident
            check("release", client.delete("/api/imports/" + ident))
            check("gone", client.post("/api/encoder/jobs", json=args), 404)
            for label, uri in [("v1", "/api/encoder/notebook"), ("v2", "/api/handoffs/colab/notebook")]:
                assert sha(check(label, client.get(uri))) == one["notebook_sha256"]
            folder = Path(root) / "imports" / ("b" * 32)
            folder.mkdir()
            (folder / "source.bin").write_bytes(png)
            body = dict(
                import_id=folder.name,
                original_name="a.png",
                profile_id="image_to_jpeg",
                client_request_id="fixture",
            )
            other = check("convert-import", client.post("/api/jobs/import", json=body), 202)
            assert finish(other, "imported") == jpeg
            assert not folder.exists()
            assert check("retry", client.post("/api/jobs/import", json=body), 202) == other
            check(
                "conflict", client.post("/api/jobs/import", json={**body, "profile_id": "image_to_bmp"}), 409
            )
            check(
                "terminal-control",
                client.post("/api/jobs/" + other["job_id"] + "/control", json={"action": "pause"}),
                409,
            )
            archive = check(
                "archive",
                client.post("/api/archives", json={"job_ids": [job["job_id"], other["job_id"]]}),
                201,
            )
            raw = check("zip", client.get("/api/archives/" + archive["archive_id"] + "/result"))
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                assert z.testzip() is None and len(set(z.namelist())) == 2
                assert all(z.read(f) == jpeg for f in z.namelist())
            assert len(check("history", client.get("/api/history"))["items"]) == 3
            check("clear", client.delete("/api/history/terminal"))
            assert not client.get("/api/history").json["items"]
            assert movie.read_bytes() == clip
            result = geometry(output)
            assert (result["width"], result["height"]) == (1280, 720)
        finally:
            app.extensions["batchconv_manager"].close()
        assert not events
        return dict(
            metrics=metrics,
            api=table,
            responses=responses,
            input_image_sha256=sha(png),
            jpeg_sha256=sha(jpeg),
            output_sha256=sha(output),
            video=result,
            python_socket_events=len(events),
        )


def main():
    if not __debug__ or sys.platform != "linux":
        raise SystemExit("Run under Linux without -O")
    if len(sys.argv) == 2:
        print(json.dumps(sample(Path(sys.argv[1]))))
        return
    with tempfile.TemporaryDirectory() as folder:
        movie = Path(folder) / "test.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"testsrc2=size=1306x734:rate={RATE}",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=48000:duration=2",
                "-frames:v",
                str(FRAMES),
                "-threads:v",
                "1",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(movie),
            ],
            check=True,
            timeout=60,
        )
        source = geometry(movie.read_bytes())
        assert (source["width"], source["height"]) == (1306, 734)

        def run():
            return json.loads(
                subprocess.check_output(
                    [sys.executable, __file__, str(movie)],
                    env={**os.environ, "PYTHONPATH": str(Path.cwd())},
                    timeout=150,
                )
            )

        reference = run()
        samples = []
        for _ in range(5):
            current = run()
            for key in [
                "api",
                "responses",
                "input_image_sha256",
                "jpeg_sha256",
                "video",
                "python_socket_events",
            ]:
                assert reference[key] == current.pop(key)
            samples.append(current)
        del reference["metrics"], reference["output_sha256"]
        median = {
            key: statistics.median(sample["metrics"][key] for sample in samples)
            for key in samples[0]["metrics"]
        }
        print(
            json.dumps(
                dict(
                    source=source,
                    source_sha256=sha(movie.read_bytes()),
                    median=median,
                    samples=samples,
                    **reference,
                ),
                indent=2,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()

"""Record S0 option parsing at the legacy endpoints using a generated clip."""

import io
import json
import subprocess
import tempfile
import time
from pathlib import Path

from batchconv.api import create_app
from batchconv.settings import Settings


def probe(app, data):
    client = app.test_client()
    client.environ_base["HTTP_X_APP_TOKEN"] = app.config["APP_TOKEN"]
    src = client.post("/api/encoder/analyze", data={"file": (io.BytesIO(data), "example.mp4")})
    assert src.status_code == 200
    args = dict(input_id=src.json["input_id"], original_name="example.mp4", job_type="encoder_compatibility")
    rows = []
    for name, options in (
        ("omitted", {}),
        ("object", {"options": {}}),
        ("null", {"options": None}),
        ("false", {"options": False}),
        ("zero", {"options": 0}),
        ("empty string", {"options": ""}),
        ("empty array", {"options": []}),
        ("nonempty array", {"options": [1]}),
        ("unknown key", {"options": {"other": 1}}),
        ("invalid fps type", {"options": {"fps": True}}),
    ):
        body = {**args, **options}
        v1 = client.post("/api/encoder/colab-manifest", json=body)
        item = {**options, "job_type": args["job_type"]}
        v2 = client.post(
            "/api/handoffs/colab",
            data={
                "request": json.dumps({"locale": "en", "items": [item]}),
                "0": (io.BytesIO(data), "example.mp4"),
            },
        )
        local = client.post("/api/encoder/jobs", json=body)
        row = dict(options=name, local=local.status_code, v1=v1.status_code, v2=v2.status_code)
        if local.status_code == 202:
            until = time.monotonic() + 40
            while time.monotonic() < until:
                state = client.get("/api/jobs/" + local.json["job_id"]).json["status"]
                if state in {"completed", "failed", "cancelled"}:
                    row["terminal"] = state
                    break
                time.sleep(0.05)
            assert row.get("terminal") == "completed"
        rows.append(row)
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        clip = root / "example.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=duration=1:size=128x72:rate=25",
                "-c:v",
                "libx264",
                "-threads:v",
                "1",
                str(clip),
            ],
            check=True,
            timeout=30,
        )
        app = create_app(Settings.for_desktop(root / "data"))
        try:
            print(json.dumps(probe(app, clip.read_bytes()), indent=2))
        finally:
            app.extensions["batchconv_manager"].close()

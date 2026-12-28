"""QA-005. Run in a minimal Python environment without FFmpeg or FFprobe."""

import io
import shutil
import tempfile
import time
from pathlib import Path

from PIL import Image

from batchconv.api import create_app
from batchconv.settings import Settings


def check(client):
    client.environ_base["HTTP_X_APP_TOKEN"] = "local"
    media = client.get("/api/formats").get_json()
    cap = client.get("/api/encoder/capabilities").get_json()
    assert not media["ffmpeg_available"] and not cap["ffprobe_available"]
    assert not cap["local_available"] and not cap["profiles"]
    assert cap["compute_providers"]["local"]["reason"] == "ffmpeg_unavailable"
    assert {p["family"] for p in media["profiles"]} == {"image"}
    buf = io.BytesIO()
    Image.new("RGB", (47, 53), "purple").save(buf, "PNG")
    buf.seek(0)
    response = client.post("/api/jobs", data={"profile_id": "image_to_jpeg", "file": (buf, "color.png")})
    assert response.status_code == 202
    endpoint = "/api/jobs/" + response.json["job_id"]
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        status = client.get(endpoint).json["status"]
        if status in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.05)
    assert status == "completed"
    with Image.open(io.BytesIO(client.get(endpoint + "/result").data)) as image:
        image.load()
        assert image.size == (47, 53) and image.format == "JPEG"
    print("PASS QA-005 PNG to JPEG, no local audio/video profiles, reason ffmpeg_unavailable")


def main():
    assert shutil.which("ffmpeg") is None and shutil.which("ffprobe") is None
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(Settings.for_desktop(Path(tmp)), api_token="local")
        try:
            with app.test_client() as client:
                check(client)
        finally:
            app.extensions["batchconv_manager"].close()


if __name__ == "__main__":
    main()

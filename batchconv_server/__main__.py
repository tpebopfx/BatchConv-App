"""Run one self-contained local round trip, then close and remove temporary data."""

import io
import tempfile
import time
from contextlib import closing
from pathlib import Path

from PIL import Image

from .lab import serve
from .storage import Store, sha
from .worker import PROFILE, SAMPLE, SIZE


def exchange(client, token):
    def request(path, expected=200, **kwargs):
        status, data, _ = client.call(path, token, **kwargs)
        if status != expected:
            raise RuntimeError(f"unexpected_response_{status}")
        return data

    cap = request("/capabilities")
    upload = request(
        "/uploads",
        201,
        method="POST",
        key="upload",
        body=dict(display_name="sample.bmp", media_kind="image", size_bytes=len(SAMPLE), sha256=sha(SAMPLE)),
    )
    path = "/uploads/" + upload["upload_id"]
    request(path, 204, method="PATCH", body=SAMPLE, extra={"Upload-Offset": "0"})
    asset = request(path + "/complete", method="POST", key="complete", body={})
    plan = request(
        "/preparations",
        201,
        method="POST",
        key="prepare",
        body=dict(
            profile_id=PROFILE, asset_id=asset["asset_id"], capability_revision=cap["capability_revision"]
        ),
    )
    job = request(
        "/jobs",
        202,
        method="POST",
        key="submit",
        body=dict(
            preparation_id=plan["preparation_id"], plan_digest=plan["plan_digest"], client_request_id="submit"
        ),
    )
    job_path = "/jobs/" + job["job_id"]
    deadline = time.monotonic() + 20
    while True:
        state = request(job_path)
        if state["status"] == "completed":
            break
        if state["status"] == "failed" or time.monotonic() > deadline:
            raise RuntimeError("conversion_failed")
        time.sleep(0.05)
    meta = request(job_path + "/artifacts")["artifacts"][0]
    data = request("/artifacts/" + meta["artifact_id"])
    if len(data) != meta["size_bytes"] or sha(data) != meta["sha256"]:
        raise RuntimeError("bad_artifact")
    with Image.open(io.BytesIO(data), formats=("PNG",)) as result:
        result.load()
        if result.size != SIZE or result.getpixel((1, 2)) != (209, 123, 45):
            raise RuntimeError("bad_pixels")


def main():
    with tempfile.TemporaryDirectory() as tmp, closing(Store(Path(tmp))) as store, serve(store) as client:
        _, token = store.provision()
        exchange(client, token)
    print("PASS S3 · HTTPS · synthetic BMP to verified PNG · listener stopped")


if __name__ == "__main__":
    main()

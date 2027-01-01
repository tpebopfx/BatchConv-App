"""Build real handoffs in the application, copy only user deliverables to the test kernel."""

import json
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from PIL import Image

from batchconv.encoder import build_colab_manifest
from batchconv.handoff import batch, converter_item, describe_source, encoder_item


def fixtures(folder):
    image = folder / "test.jpg"
    clip = folder / "Клип 28.77.mp4"
    Image.new("RGB", (21, 35), "green").save(image)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x196:duration=2:rate=2877/100",
            "-threads",
            "1",
            "-c:v",
            "libx264",
            str(clip),
        ],
        check=True,
        timeout=40,
    )
    shutil.copyfile(image, folder / "renamed.jpg")
    shutil.copyfile(clip, folder / "renamed.mp4")
    with image.open("rb") as data:
        photo = describe_source(image.name, data)
    with clip.open("rb") as data:
        video = describe_source(clip.name, data)
    single = build_colab_manifest(
        clip.name,
        video["size_bytes"],
        "encoder_compatibility",
        {"speed_preset": "fastest"},
        video["sha256"],
    )
    mixed = batch([converter_item(photo, "image_to_png"), encoder_item(video, "encoder_remux", {})], "ru")
    (folder / "v1.json").write_text(json.dumps(single))
    single["source"]["sha256"] = "0" * 64
    (folder / "v1-bad-digest.json").write_text(json.dumps(single))
    (folder / "v2.json").write_text(json.dumps(mixed))
    mixed["items"][0]["source"]["size_bytes"] = True
    (folder / "bad-schema.json").write_text(json.dumps(mixed))


def test_notebook_offline(tmp_path):
    fixtures(tmp_path)
    shutil.copy("colab/BatchConv_Encoder.ipynb", tmp_path)
    original = {p: sha256(p.read_bytes()).digest() for p in tmp_path.iterdir()}
    process = subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve().with_name("offline_cells.py"))],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=150,
    )
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout) == {
        "scenarios": 7,
        "python_socket_events": 0,
        "seccomp": sys.platform.startswith("linux"),
    }
    assert all(sha256(p.read_bytes()).digest() == digest for p, digest in original.items())

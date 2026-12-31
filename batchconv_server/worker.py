"""A single FIFO scheduler. Only a precomputed synthetic source reaches Pillow."""

import io
import multiprocessing
import tempfile
import threading
from pathlib import Path

from PIL import Image, __version__

from batchconv.tools.converter.image.formats import profiles
from batchconv.tools.converter.image.pillow_engine import convert_image, verify_image_output

from .storage import sha

PROFILE = "image_to_png"
REVISION = "lab1-" + __version__
SIZE = (12, 8)


def fixture():
    stream = io.BytesIO()
    image = Image.new("RGB", SIZE, "navy")
    image.putpixel((1, 2), (209, 123, 45))
    image.save(stream, "BMP")
    return stream.getvalue()


SAMPLE = fixture()


def render(source, candidate):
    if source.read_bytes() != SAMPLE:
        raise ValueError("unexpected_source")
    size = convert_image(
        source, candidate, profiles()[PROFILE], SIZE[0] * SIZE[1], original_name="sample.bmp"
    )
    verify_image_output(candidate, "PNG", size)


def convert(row):
    if row["data"] != SAMPLE or row["digest"] != sha(SAMPLE) or row["revision"] != REVISION:
        raise ValueError("invalid_input")
    with tempfile.TemporaryDirectory(prefix="batchconv-lab-") as temp:
        source = Path(temp) / "source.bin"
        candidate = Path(temp) / "output.part"
        source.write_bytes(SAMPLE)
        child = multiprocessing.get_context("spawn").Process(target=render, args=(source, candidate))
        child.start()
        try:
            child.join(12)
            if child.exitcode != 0:
                raise RuntimeError("worker_failed")
        finally:
            if child.is_alive():
                child.kill()
                child.join()
            child.close()
        if candidate.is_symlink() or not 0 < candidate.stat().st_size <= 4096:
            raise ValueError("invalid_size")
        verify_image_output(candidate, "PNG", SIZE)
        with Image.open(candidate, formats=("PNG",)) as png, Image.open(source, formats=("BMP",)) as bmp:
            if png.convert("RGB").tobytes() != bmp.convert("RGB").tobytes():
                raise ValueError("bad_pixels")
        return candidate.read_bytes()


class Scheduler:
    def __init__(self, store):
        self.store = store
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.thread = threading.Thread(target=self.run, name="s3-scheduler")
        self.failed = False

    def run(self):
        try:
            while not self.stop.is_set():
                self.wake.clear()
                row = self.store.claim()
                if not row:
                    self.wake.wait()
                    continue
                try:
                    data = convert(row)
                except (OSError, RuntimeError, ValueError):
                    data = None
                self.store.finish(row["id"], data)
        finally:
            # Reject new submissions if the consumer ever exits unexpectedly.
            if not self.stop.is_set():
                self.failed = True

    def close(self):
        self.stop.set()
        self.wake.set()
        self.thread.join()

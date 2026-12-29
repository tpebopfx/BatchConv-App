"""Opt-in Linux checks with a child-only address limit and the kernel's full device."""

import errno
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from batchconv.converters import run_ffmpeg
from batchconv.jobs import resource_error


def limited_child():
    import resource

    # Use an isolated child, without exhausting the host or changing the parent limit.
    pages = int(Path("/proc/self/statm").read_text().split()[0])
    current = pages * os.sysconf("SC_PAGE_SIZE")
    hard = resource.getrlimit(resource.RLIMIT_AS)[1]
    resource.setrlimit(resource.RLIMIT_AS, (current + 8 * 1024**2, hard))
    try:
        bytearray(64 * 1024**2)
    except MemoryError as exc:
        assert resource_error(exc) == "insufficient_memory"
        return
    raise AssertionError("Expected MemoryError under the process limit")


def main():
    if not __debug__ or not sys.platform.startswith("linux"):
        raise RuntimeError("Linux with assertions enabled is required")
    if sys.argv[1:] == ["--child"]:
        limited_child()
        return
    subprocess.run([sys.executable, "-m", "scripts.pressure_check", "--child"], check=True, timeout=30)
    print("PASS child address-space limit")
    full = Path("/dev/full")
    assert full.is_char_device()
    try:
        with full.open("wb", buffering=0) as sink:
            sink.write(b"x")
    except OSError as exc:
        assert exc.errno == errno.ENOSPC and resource_error(exc) == "insufficient_storage"
    else:
        raise AssertionError("Expected ENOSPC")
    with tempfile.TemporaryDirectory() as name:
        source = Path(name) / "input.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=2:seed=23", str(source)], check=True
        )
        before = source.read_bytes()
        try:
            run_ffmpeg(
                "ffmpeg",
                source,
                full,
                None,
                20,
                threading.Event(),
                lambda *_: None,
                threading.Event(),
                lambda _: None,
                command_override=[
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-y",
                    "-i",
                    str(source),
                    "-f",
                    "wav",
                    str(full),
                ],
            )
        except RuntimeError as exc:
            assert str(exc) == "insufficient_storage", str(exc)
        else:
            raise AssertionError("FFmpeg did not report the failed write")
        assert before == source.read_bytes()
    print("PASS kernel ENOSPC, FFmpeg failed write and unchanged source")


if __name__ == "__main__":
    main()

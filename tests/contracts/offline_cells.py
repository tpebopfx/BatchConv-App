"""Exercise an exported .ipynb in a fresh interpreter. No project imports here."""

import ctypes
import errno
import io
import json
import shutil
import subprocess
import sys
import tempfile
import types
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image


def deny_sockets():
    """On Linux the one-way filter also applies to FFmpeg and FFprobe children."""
    lib = ctypes.CDLL("libseccomp.so.2")
    ptr, uint, cint = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int
    lib.seccomp_init.argtypes = [uint]
    lib.seccomp_init.restype = ptr
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ptr, uint, cint, uint]
    lib.seccomp_load.argtypes = [ptr]
    lib.seccomp_release.argtypes = [ptr]
    lib.seccomp_release.restype = None
    ctx = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("seccomp_init")
    try:
        for name in (b"socket", b"connect"):
            number = lib.seccomp_syscall_resolve_name(name)
            action = 0x00050000 | errno.EACCES  # SCMP_ACT_ERRNO
            if number < 0 or lib.seccomp_rule_add(ctx, action, number, 0) != 0:
                raise RuntimeError(f"seccomp_rule_add({name})")
        if lib.seccomp_load(ctx) != 0:
            raise RuntimeError("seccomp_load")
    finally:
        lib.seccomp_release(ctx)

    # Verify inheritance before executing even the first cell.
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
import errno, socket
for family in (socket.AF_INET, socket.AF_INET6):
    try:
        socket.socket(family).close()
    except PermissionError as exc:
        assert exc.errno == errno.EACCES
    else:
        raise AssertionError('child can create sockets')
""",
        ],
        check=True,
        timeout=15,
    )


def run():
    assert sys.flags.isolated and "batchconv" not in sys.modules
    base = Path.cwd()
    tempfile.tempdir = str(base)
    notebook = json.loads(Path("BatchConv_Encoder.ipynb").read_text(encoding="utf-8"))
    cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    assert [cell["id"] for cell in cells] == ["check", "worker", "run"]
    code = [compile("".join(cell["source"]), cell["id"], "exec") for cell in cells]
    uploads, downloads, network = [], [], []

    def upload():
        assert uploads, "Unexpected file selection"
        for name in uploads.pop(0):
            shutil.copyfile(base / name, Path.cwd() / name)

    def download(name):
        path = Path(name).resolve()
        assert path.is_relative_to(scope["root"] / "exports") and path.is_file()
        downloads.append(path)

    def offline(event, args):
        if event.startswith("socket."):
            network.append(event)
            raise AssertionError(event)

    if sys.platform.startswith("linux"):
        deny_sockets()
    sys.addaudithook(offline)
    google = types.ModuleType("google")
    colab = types.ModuleType("google.colab")
    google.colab = colab
    colab.files = types.SimpleNamespace(upload=upload, download=download)
    sys.modules.update({"google": google, "google.colab": colab})
    scope = {}
    for cell in code[:2]:
        exec(cell, scope)
    root = scope["root"]
    assert root.parent == base
    assert Path(scope["worker"].__file__).parent == root

    submissions = 0

    def submit(document, sources=None):
        nonlocal submissions
        submissions += 1
        assert not uploads
        downloads.clear()
        uploads.append([document])
        if sources is not None:
            uploads.append(sources)
        try:
            exec(code[2], scope)
        finally:
            assert not uploads and Path.cwd() == base
        return scope["report"]

    # A repeated run uses the same kernel. Neither an obsolete download nor a
    # file from an earlier selection may be returned for a rejected job.
    clip = "Клип 28.77.mp4"
    single = submit("v1.json", [clip])
    assert downloads == [Path(single["output_path"])]
    assert single["output"]["codec"] == "h264"
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-of",
            "json",
            "-show_entries",
            "stream=width,height,avg_frame_rate,nb_frames",
            str(downloads[0]),
        ],
        timeout=20,
    )
    assert json.loads(probe)["streams"] == [
        {"width": 320, "height": 196, "avg_frame_rate": "2877/100", "nb_frames": "58"}
    ]
    for document, sources, reason in [
        ("v1.json", ["renamed.mp4"], "filename"),
        ("v1-bad-digest.json", [clip], "checksum"),
        ("bad-schema.json", None, "invalid_manifest"),
    ]:
        try:
            submit(document, sources)
        except scope["worker"].WorkerError as exc:
            assert reason in str(exc), str(exc)
        else:
            raise AssertionError("Invalid request accepted")
        assert not downloads

    def check_batch(sources, expected):
        result = submit("v2.json", sources)
        rows = result["items"]
        assert [row.get("error", row["status"]) for row in rows] == expected
        good = [Path(row["output_path"]) for row in rows if row["status"] == "completed"]
        if good:
            assert downloads == [Path(result["zip"])]
            with zipfile.ZipFile(downloads[0]) as archive:
                assert archive.testzip() is None
                assert archive.namelist() == [path.name for path in good]
                for path in good:
                    assert archive.read(path.name) == path.read_bytes()
                with Image.open(io.BytesIO(archive.read(good[0].name))) as image:
                    image.load()
                    assert image.size == (21, 35) and image.format == "PNG"
        else:
            assert not downloads and "zip" not in result

    failed = "source_checksum_mismatch"
    check_batch(["renamed.jpg"], [failed, failed])
    check_batch(["test.jpg"], ["completed", failed])
    check_batch([clip, "test.jpg"], ["completed", "completed"])
    assert not network
    for name, module in sys.modules.items():
        if name == "batchconv" or name.startswith("batchconv."):
            assert Path(module.__file__).is_relative_to(root), name
    return {
        "scenarios": submissions,
        "python_socket_events": len(network),
        "seccomp": sys.platform.startswith("linux"),
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    with redirect_stdout(io.StringIO()):
        results = run()
    print(json.dumps(results))

"""QA-093. Some decoders report errors on stderr and exit with code zero."""

import subprocess
import sys
import threading

import pytest

from batchconv.converters import verify_media_output


def simulate_verifier(monkeypatch, tmp_path, program):
    media = tmp_path / "result.mka"
    media.write_bytes(b"fixture")
    launch = subprocess.Popen

    def process(command, **kwargs):
        assert command[command.index("-v") + 1] == "error"
        assert "-xerror" in command and "0:a?" in command and "0:v?" in command
        return launch([sys.executable, "-c", program], **kwargs)

    monkeypatch.setattr(subprocess, "Popen", process)
    return media


@pytest.mark.parametrize(
    "program",
    [
        "import sys; sys.stderr.write('invalid residual')",
        "import sys; sys.stderr.buffer.write(b'x' * 2097152)",
        "raise SystemExit(1)",
    ],
)
def test_reject_decoder_diagnostics(monkeypatch, tmp_path, program):
    media = simulate_verifier(monkeypatch, tmp_path, program)
    with pytest.raises(RuntimeError, match="^output_verification_failed$"):
        verify_media_output("ffmpeg", media, timeout_seconds=10)


def test_cancel_verify_does_not_report_corruption(monkeypatch, tmp_path):
    media = simulate_verifier(monkeypatch, tmp_path, "import time; time.sleep(60)")
    cancel = threading.Event()

    def stop(process):
        cancel.set()
        process.terminate()

    with pytest.raises(InterruptedError, match="cancelled"):
        verify_media_output("ffmpeg", media, 10, stop, cancel)


def test_verification_timeout_cleans_up(monkeypatch, tmp_path):
    media = simulate_verifier(monkeypatch, tmp_path, "import time; time.sleep(60)")
    processes = []
    with pytest.raises(subprocess.TimeoutExpired):
        verify_media_output("ffmpeg", media, 0.1, processes.append)
    assert processes[0].poll() is not None


@pytest.mark.parametrize(
    "message,code",
    [
        ("x" * 4090 + "No space left on device", "insufficient_storage"),
        ("Cannot allocate memory", "insufficient_memory"),
        ("decoder error", "ffmpeg_failed"),
    ],
    ids=["disk-split", "oom", "decoder"],
)
def test_encoder_rejects_stderr_even_on_zero_exit(message, code, monkeypatch, tmp_path):
    from batchconv.converters import run_ffmpeg

    launch = subprocess.Popen

    def simulate(cmd, **kwargs):
        assert "-xerror" in cmd and "crccheck+explode" in cmd
        return launch([sys.executable, "-c", f"import sys;sys.stderr.write({message!r})"], **kwargs)

    monkeypatch.setattr(subprocess, "Popen", simulate)
    with pytest.raises(RuntimeError, match=f"^{code}$"):
        run_ffmpeg(
            "ffmpeg",
            tmp_path / "in",
            tmp_path / "out",
            None,
            10,
            threading.Event(),
            lambda *_: None,
            threading.Event(),
            lambda _: None,
            command_override=["ffmpeg", "-i", "in", "out"],
        )

import shutil
import subprocess
import time
import zipfile

import pytest
from PIL import Image

from batchconv.database import HistoryDatabase
from batchconv.formats import FormatRegistry
from batchconv.jobs import JobManager, path_is_inside, safe_display_name
from batchconv.settings import Settings


def wait_terminal(manager: JobManager, job_id: str, timeout: float = 20.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = manager.status(job_id)
        if status and status["status"] in manager.TERMINAL:
            return status
        time.sleep(0.04)
    raise TimeoutError(f"job did not finish: {manager.status(job_id)}")


def test_image_conversion_produces_a_new_verified_output_and_zip(tmp_path):
    settings = Settings.for_desktop(tmp_path / "data")
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        source_dir = settings.work_dir / "incoming"
        source_dir.mkdir()
        source = source_dir / "source.bin"
        Image.new("RGBA", (32, 16), (20, 80, 200, 90)).save(source, "PNG")
        original_bytes = source.read_bytes()
        job = manager.enqueue("portrait.png", registry.get("image_to_jpeg"), source, len(original_bytes))

        final = wait_terminal(manager, job["job_id"])
        assert final["status"] == "completed"
        output_path, _ = manager.get_output(job["job_id"])
        output_bytes = output_path.read_bytes()
        assert output_bytes != original_bytes
        assert output_bytes.startswith(b"\xff\xd8\xff")
        with Image.open(output_path) as image:
            assert image.format == "JPEG"

        archive_id, archive_path = manager.create_archive([job["job_id"]])
        assert archive_id and archive_path.exists()
        with zipfile.ZipFile(archive_path) as archive:
            names = archive.namelist()
            assert names == ["portrait.jpg"]
            assert archive.read(names[0]) == output_bytes
    finally:
        manager.close()


def test_native_saf_import_directory_is_accepted_and_cleaned_after_job(tmp_path):
    settings = Settings.for_desktop(tmp_path / "data")
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        import_id = "a" * 32
        source_dir = settings.import_dir / import_id
        source_dir.mkdir(parents=True)
        source = source_dir / "source.bin"
        Image.new("RGB", (12, 8), "orange").save(source, "PNG")
        job = manager.enqueue("from_saf.png", registry.get("image_to_jpeg"), source, source.stat().st_size)
        result = wait_terminal(manager, job["job_id"])
        assert result["status"] == "completed"
        assert not source_dir.exists()
        output, _ = manager.get_output(job["job_id"])
        assert output.read_bytes().startswith(b"\xff\xd8\xff")
    finally:
        manager.close()


def test_cancel_while_queued_or_preparing_never_marks_completed(tmp_path):
    settings = Settings.for_desktop(tmp_path / "data")
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        source_dir = settings.work_dir / "incoming"
        source_dir.mkdir()
        source = source_dir / "source.bin"
        Image.new("RGB", (128, 128), "blue").save(source, "PNG")
        job = manager.enqueue("image.png", registry.get("image_to_jpeg"), source, source.stat().st_size)
        success, _ = manager.control(job["job_id"], "cancel")
        assert success
        final = wait_terminal(manager, job["job_id"])
        assert final["status"] == "cancelled"
        assert manager.get_output(job["job_id"]) is None
    finally:
        manager.close()


def test_optional_ffmpeg_video_roundtrip(tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg is not installed in the test environment")
    registry = FormatRegistry()
    profiles = [profile for profile in registry.all() if profile.family == "video"]
    if not profiles:
        pytest.skip("This environment does not expose a tested video profile")
    if "libx264" not in registry.encoders or "aac" not in registry.encoders:
        pytest.skip("A fixture encoder for AVC/AAC input is unavailable")

    source_video = tmp_path / "sample.mp4"
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "testsrc=size=160x90:rate=12",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:sample_rate=44100",
        "-t",
        "1",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(source_video),
    ]
    subprocess.run(command, check=True, timeout=30)

    settings = Settings.for_desktop(tmp_path / "data")
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        for profile in profiles:
            source_dir = settings.work_dir / profile.profile_id
            source_dir.mkdir()
            copied = source_dir / "source.bin"
            copied.write_bytes(source_video.read_bytes())
            job = manager.enqueue("video.mp4", profile, copied, copied.stat().st_size)
            final = wait_terminal(manager, job["job_id"], timeout=30)
            assert final["status"] == "completed", {"profile": profile.profile_id, **final}
            output, _ = manager.get_output(job["job_id"])
            assert output and output.stat().st_size > 0
    finally:
        manager.close()


def test_optional_ffmpeg_audio_profiles_roundtrip(tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("FFmpeg is not installed in the test environment")
    registry = FormatRegistry()
    profiles = [
        profile
        for profile in registry.all()
        if profile.family == "audio" and ".wav" in profile.accepted_input_extensions
    ]
    if not profiles:
        pytest.skip("This environment does not expose audio output profiles")

    source_audio = tmp_path / "sample.wav"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=44100",
            "-t",
            "0.8",
            "-c:a",
            "pcm_s16le",
            str(source_audio),
        ],
        check=True,
        timeout=30,
    )

    settings = Settings.for_desktop(tmp_path / "audio-data")
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        for profile in profiles:
            source_dir = settings.work_dir / profile.profile_id
            source_dir.mkdir()
            copied = source_dir / "source.bin"
            copied.write_bytes(source_audio.read_bytes())
            job = manager.enqueue("tone.wav", profile, copied, copied.stat().st_size)
            final = wait_terminal(manager, job["job_id"], timeout=30)
            assert final["status"] == "completed", {"profile": profile.profile_id, **final}
            output, _ = manager.get_output(job["job_id"])
            assert output and output.stat().st_size > 0
    finally:
        manager.close()


def test_display_name_and_path_containment(tmp_path):
    assert safe_display_name("../../secret\\payload.png") == "payload.png"
    root = tmp_path / "root"
    root.mkdir()
    assert path_is_inside(root, root / "child")
    assert not path_is_inside(root, tmp_path / "outside")


def test_output_size_limit_fails_job_and_removes_partial_data(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "limited-data",
        max_output_bytes=16,
        min_free_bytes=1024,
    )
    settings.prepare()
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        source_dir = settings.work_dir / "input"
        source_dir.mkdir()
        source = source_dir / "source.bin"
        Image.new("RGB", (32, 32), "purple").save(source, "PNG")
        job = manager.enqueue(
            "large-output.png", registry.get("image_to_jpeg"), source, source.stat().st_size
        )
        status = wait_terminal(manager, job["job_id"])
        assert status["status"] == "failed"
        assert status["error_code"] == "output_too_large"
        assert manager.get_output(job["job_id"]) is None
        assert not source_dir.exists()
    finally:
        manager.close()


def test_racing_queue_full_preserves_native_saf_import_for_retry(tmp_path):
    import queue as queue_module

    class RaceFullQueue(queue_module.Queue):
        def put_nowait(self, item):
            raise queue_module.Full

    settings = Settings.for_desktop(tmp_path / "race-data")
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        manager._queue = RaceFullQueue(maxsize=settings.max_queue_size)
        import_dir = settings.import_dir / ("d" * 32)
        import_dir.mkdir(parents=True)
        source = import_dir / "source.bin"
        Image.new("RGB", (8, 8), "green").save(source, "PNG")
        with pytest.raises(queue_module.Full):
            manager.enqueue("retry.png", registry.get("image_to_jpeg"), source, source.stat().st_size)
        assert source.is_file(), "A queue-full response must allow the SAF import to be retried"
        assert database.restore_jobs() == []
    finally:
        manager.close()


def test_clear_terminal_history_removes_private_result_but_not_active_jobs(tmp_path):
    settings = Settings.for_desktop(tmp_path / "data")
    registry = FormatRegistry(ffmpeg_path=None)
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    try:
        source = settings.work_dir / "clear-me" / "source.bin"
        source.parent.mkdir(parents=True)
        Image.new("RGB", (8, 8), (10, 30, 50)).save(source, "PNG")
        profile = registry.get("image_to_jpeg")
        job = manager.enqueue("clear-me.png", profile, source, source.stat().st_size)
        status = wait_terminal(manager, job["job_id"])
        assert status["status"] == "completed"
        result = manager.get_output(job["job_id"])[0]
        assert result.is_file()
        assert manager.clear_terminal_history() == 1
        assert not result.exists()
        assert manager.status(job["job_id"]) is None
        assert database.list_jobs() == []
    finally:
        manager.close()

"""Exercise the live local queue, test-only registry injection and API boundaries."""

import hashlib
import io
import threading
import time
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PIL import Image

from batchconv.api import create_app
from batchconv.compute.preparation import LocalSource
from batchconv.core.errors import ContractError
from batchconv.core.models import JobRef, JobSpec
from batchconv.formats import FormatRegistry
from batchconv.settings import Settings
from batchconv.tools.base import ExecutionPlan, ToolDescriptor
from batchconv.tools.registry import ToolRegistry


@pytest.fixture
def service(tmp_path):
    settings = Settings.for_desktop(tmp_path)
    formats = FormatRegistry(ffmpeg_path=str(tmp_path / "absent"))
    app = create_app(settings, registry=formats)
    instance = app.extensions["batchconv_service"]
    try:
        yield instance
    finally:
        instance.manager.close()


def image_source(service):
    path = service.settings.import_dir / ("a" * 32) / "source.bin"
    path.parent.mkdir()
    Image.new("RGB", (17, 11), "green").save(path, "PNG")
    return LocalSource.capture(service.settings, path, "тест.png", path.stat().st_size)


def finished(provider, ref):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        snapshot = provider.status(ref)
        if snapshot.status in ("completed", "failed", "cancelled"):
            return snapshot
        time.sleep(0.01)
    pytest.fail("job did not finish")


def test_legacy_capabilities_without_inventory():
    from batchconv.compute.local import LocalComputeProvider

    assert LocalComputeProvider(False).capabilities().availability == "disabled"
    assert LocalComputeProvider(True).capabilities().availability == "ready"


def test_one_use_preparation_and_provider_binding(service):
    local = service.local
    src = image_source(service)
    spec = JobSpec("converter", "convert", src.asset, "image_to_jpeg")
    token = local.prepare(spec, src, retain_import=True)
    assert len(token.plan_digest) == 64 and str(src.path) not in repr(token)
    assert src.asset.sha256 == hashlib.sha256(src.path.read_bytes()).hexdigest()
    assert not local.capabilities().available and "image_to_jpeg" in local.capabilities().profiles
    assert local.prepare(spec, src).plan_digest == token.plan_digest
    with pytest.raises(ContractError, match="invalid_preparation"):
        local.submit(replace(token, spec=replace(spec, profile_id="image_to_png")))
    submitted = local.submit(token)
    with pytest.raises(ContractError, match="invalid_preparation"):
        local.submit(token)
    ref = submitted.ref
    assert ref.provider_id == "local"
    invalid = JobRef("colab_notebook", ref.job_id)
    for check in (local.status, local.artifact, lambda r: local.control(r, "cancel")):
        with pytest.raises(ContractError, match="invalid_provider"):
            check(invalid)
    assert finished(local, ref).status == "completed"
    with Image.open(local.artifact(ref)[0]) as image:
        assert image.format == "JPEG" and image.size == (17, 11)
    assert len(service.manager.database.list_jobs()) == 1
    assert src.path.is_file()


@pytest.mark.parametrize(
    "change,code",
    [
        ("revision", "capabilities_changed"),
        ("expired", "invalid_preparation"),
        ("modified", "source_unavailable"),
        ("replacement", "source_unavailable"),
        ("symlink", "source_unavailable"),
        ("missing", "source_unavailable"),
    ],
)
def test_reject_stale_preparation(service, monkeypatch, change, code):
    src = image_source(service)
    local = service.local
    spec = JobSpec("converter", "convert", src.asset, "image_to_jpeg")
    prepared = local.prepare(spec, src, retain_import=True)
    if change == "revision":
        local.formats.encoders.add("test_codec")
    elif change == "expired":
        monkeypatch.setattr(
            "batchconv.compute.local.time", type("Clock", (), {"monotonic": lambda: prepared.expires_at})
        )
    elif change == "modified":
        src.path.write_bytes(b"X" * src.asset.size_bytes)
    elif change == "replacement":
        other = src.path.with_suffix(".new")
        other.write_bytes(src.path.read_bytes())
        other.replace(src.path)
    elif change == "missing":
        src.path.unlink()
    else:
        other = src.path.with_suffix(".other")
        src.path.rename(other)
        src.path.symlink_to(other)
    with pytest.raises(ContractError, match=code):
        local.submit(prepared)
    assert not service.manager.database.list_jobs()
    assert not list(service.settings.work_dir.iterdir())


def test_reject_non_private_paths_before_reading(service, tmp_path):
    name = tmp_path / "foreign.bin"
    name.write_bytes(b"demo")
    with pytest.raises(ContractError, match="source_unavailable"):
        LocalSource.capture(service.settings, name, "ok.png", 4)


def test_unregistered_tool_real_queue_and_monotonic_state(service):
    running = threading.Event()
    complete = threading.Event()
    checked = threading.Event()

    class TestOnly:
        descriptor = ToolDescriptor("test_png", ("render",), ("image",), "test")
        requires_probe = False

        def validate(self, spec):
            assert not spec.options
            return spec

        def requirements(self, spec):
            return "pillow"

        def plan(self, spec, formats, analysis):
            return ExecutionPlan(formats.get("image_to_png"))

        def run(self, profile, operation, context):
            running.set()
            assert complete.wait(6)
            return context.image()

        def verify(self, profile, candidate, context):
            context.verify_image(candidate)
            checked.set()

    src = image_source(service)
    service.manager.tools = ToolRegistry([TestOnly()])
    local = service.local
    spec = JobSpec("test_png", "render", src.asset)
    with pytest.raises(ContractError, match="unsupported_module"):
        service.manual.bundle([spec], "en")
    token = local.prepare(spec, src, retain_import=True)
    ref = local.submit(token).ref
    try:
        assert running.wait(5)
        active = local.status(ref)
        assert active.progress is None and active.can_cancel and not active.can_pause
        assert active == local.status(ref)
        assert not local.artifact(ref)
        assert local.control(ref, "pause") == (False, "invalid_transition")
    finally:
        complete.set()
    done = finished(local, ref)
    assert checked.is_set() and done.status == "completed"
    assert done.module_id == "test_png" and done.elapsed_seconds >= 0 and done.eta_seconds == 0.0
    assert done.progress == 1 and done.revision > active.revision
    assert not any([done.can_pause, done.can_resume, done.can_cancel])
    assert not local.control(ref, "cancel")[0]
    assert local.status(ref) == done and service.status(ref.job_id)["progress"] == 100
    assert "revision" not in service.status(ref.job_id)
    assert local.artifact(ref)[0].stat().st_size == done.output_bytes

    # Reopen the same SQLite history without installing the test-only tool.
    from batchconv.jobs import JobManager

    service.manager.close()
    restored = JobManager(service.settings, service.manager.registry, service.manager.database)
    try:
        assert restored.snapshot(ref).module_id == "test_png"
        assert restored.get_output(ref.job_id)
        assert restored.database.get_job(ref.job_id)["job_metadata"]["module_id"] == "test_png"
    finally:
        restored.close()


def test_manual_contract_accepts_portable_video_without_local_engine(service):
    source = dict(name="видео.mp4", size_bytes=1000, sha256="f" * 64)
    spec = service.handoff_item(source, {"job_type": "encoder_compatibility", "options": {"fps": 30}})
    first = service.manual.single(spec)
    second = service.bundle([spec], "ru")
    assert first["schema_version"] == 1 and second["schema_version"] == 2
    assert first["options"] == second["items"][0]["options"]
    assert first["source"] == source == second["items"][0]["source"]
    assert not service.manager.database.list_jobs()
    assert not hasattr(service.manual, "submit")


@pytest.mark.parametrize("replace_input", (True, False))
def test_admitted_job_binds_profile_and_input(service, replace_input, monkeypatch):
    src = image_source(service)
    local = service.local
    spec = JobSpec("converter", "convert", src.asset, "image_to_jpeg")
    token = local.prepare(spec, src, retain_import=True)
    with service.manager._lock:
        ref = local.submit(token).ref
        queued = local.status(ref)
        assert queued.status == "queued"
        monkeypatch.delitem(local.formats._profiles, spec.profile_id)
        if replace_input:
            src.path.write_bytes(b"x" * spec.source.size_bytes)
    done = finished(local, ref)
    assert done.revision > queued.revision and done.module_id == "converter"
    if replace_input:
        assert done.status == "failed" and done.error_code == "source_unavailable"
        assert local.artifact(ref) is None
    else:
        assert done.status == "completed"
        with Image.open(local.artifact(ref)[0]) as image:
            assert image.format == "JPEG"


def test_windows_control_projection(service, monkeypatch):
    src = image_source(service)
    local = service.local
    token = local.prepare(JobSpec("converter", "convert", src.asset, "image_to_png"), src, retain_import=True)
    with service.manager._lock:
        ref = local.submit(token).ref
        with monkeypatch.context() as patch:
            job = service.manager._jobs[ref.job_id]
            patch.setitem(job, "process", SimpleNamespace(poll=lambda: None))
            patch.setattr("batchconv.jobs.control.os", SimpleNamespace(name="nt"))
            for state, action in (("processing", "pause"), ("paused", "resume")):
                patch.setitem(job, "status", state)
                snapshot = local.status(ref)
                assert not snapshot.can_pause and not snapshot.can_resume and snapshot.can_cancel
                assert local.control(ref, action) == (False, "invalid_transition")
    assert finished(local, ref).status == "completed"


def test_upload_hashed_in_chunks(service, monkeypatch):
    content = b"x" * (1024 * 1024 + 3)
    path = service.settings.work_dir / ("c" * 32) / "source.bin"
    path.parent.mkdir()
    expected = hashlib.sha256(content).hexdigest()
    monkeypatch.setattr(hashlib, "file_digest", lambda *_: pytest.fail("second digest pass"))
    ref = LocalSource.receive(service.settings, path, "clip.mp4", io.BytesIO(content))
    assert ref.asset.sha256 == expected and ref.asset.size_bytes == len(content)
    assert path.read_bytes() == content


def test_substitution_during_processing_cannot_publish(service, monkeypatch):
    src = image_source(service)
    local = service.local
    token = local.prepare(
        JobSpec("converter", "convert", src.asset, "image_to_jpeg"), src, retain_import=True
    )
    from batchconv.jobs import runner

    original = runner.convert_image

    def swap(*args):
        size = original(*args)
        src.path.write_bytes(b"x" * src.asset.size_bytes)
        return size

    monkeypatch.setattr(runner, "convert_image", swap)
    ref = local.submit(token).ref
    assert finished(local, ref).error_code == "source_unavailable"
    assert local.artifact(ref) is None
    assert not list(service.settings.result_dir.iterdir())


@pytest.mark.parametrize(
    ("operation", "stored", "expected"),
    [
        ("convert", None, "converter"),
        ("encoder_compress_target", None, "encoder"),
        ("encoder_remux", "../bad", "encoder"),
        ("encoder_not_installed", None, "unknown"),
        ("encoder_not_installed", "custom", "custom"),
    ],
)
def test_legacy_module_lookup_uses_the_registry_not_prefixes(service, operation, stored, expected):
    row = {"job_type": operation, "job_metadata": {"module_id": stored} if stored else {}}
    from batchconv.jobs.recovery import restored_module

    assert restored_module(service.manager.tools, row) == expected


def test_ambiguous_operation_needs_explicit_module():
    first = SimpleNamespace(descriptor=ToolDescriptor("first", ("render",), ("image",), "test"))
    second = SimpleNamespace(descriptor=ToolDescriptor("second", ("render",), ("image",), "test"))
    registry = ToolRegistry([first, second])
    assert registry.resolve("second", "render") is second
    with pytest.raises(ContractError, match="ambiguous_operation"):
        registry.owner("render")
    with pytest.raises(ContractError, match="unknown_operation"):
        registry.owner("encoder_test")

import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from types import SimpleNamespace

import pytest

from batchconv.compute.base import ProviderCapabilities
from batchconv.compute.colab_handoff import ColabNotebookProvider
from batchconv.compute.local import LocalComputeProvider
from batchconv.compute.registry import ProviderRegistry
from batchconv.core.errors import ContractError
from batchconv.core.models import AssetRef, JobSpec
from batchconv.encoder import EncoderError
from batchconv.tools.base import ToolDescriptor
from batchconv.tools.registry import ToolRegistry, builtins


def source():
    return AssetRef("0" * 32, "file.mp4", 20, "f" * 64)


def test_portable_imports():
    subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            """
import sys
def offline(event,args):
    if event.startswith('socket.'):
        raise AssertionError(event)
sys.addaudithook(offline)
from batchconv.core.models import AssetRef, JobSpec, JobSnapshot
from batchconv.tools.base import ToolDescriptor
assert not set(sys.modules).intersection({'PIL','sqlite3','flask','kivy','jnius','requests','subprocess'})
""",
        ],
        check=True,
    )


def test_allowlist_only_and_generic_module():
    registry = builtins()
    assert [m.module_id for m in registry.descriptors] == ["converter", "encoder"]
    for key, operation in [("test_identity", "copy"), ("encoder", "convert"), ("converter", "shell")]:
        with pytest.raises(ContractError):
            registry.resolve(key, operation)

    class Identity:
        descriptor = ToolDescriptor("test_identity", ("copy",), ("text",), "test")

        def run(self, profile, op, ctx):
            ctx.append(op)
            return b"test"

        def verify(self, profile, result, ctx):
            assert result == b"test"
            ctx.append("verified")

    context = []
    ToolRegistry([Identity()]).process("test_identity", "copy", None, context)
    assert context == ["copy", "verified"]
    with pytest.raises(ContractError):
        ToolRegistry([Identity(), Identity()])
    with pytest.raises(ContractError):
        ColabNotebookProvider().item(JobSpec("test_identity", "copy", source()))


def test_freeze_and_normalize_options():
    raw = {"fps": 30}
    spec = JobSpec("encoder", "encoder_compatibility", source(), options=raw)
    raw["fps"] = 60
    norm = builtins().normalize(spec)
    assert norm.options["fps"] == 30 and norm.options["resolution"] == "1080p"
    with pytest.raises(TypeError):
        spec.options["fps"] = 1
    with pytest.raises(FrozenInstanceError):
        norm.operation_id = "convert"
    with pytest.raises(ContractError):
        builtins().normalize(JobSpec("converter", "convert", source(), "unknown"))
    with pytest.raises(ContractError):
        builtins().normalize(JobSpec("converter", "convert", source(), "image_to_png", {"argv": "ffmpeg"}))


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        1,
        False,
        "",
        {"argv": "-i"},
        {"url": "https://example.invalid"},
        {"fps": True},
        {"fps": 30.0},
        {"fps": float("nan")},
        {"fps": 10**300},
        {"fps": []},
        {"speed_preset": "x" * 400},
        {"target_size_bytes": True},
        {},
        {"target_size_bytes": 1_073_741_825},
    ],
)
def test_reject_invalid_specs(bad):
    with pytest.raises((ContractError, EncoderError)):
        builtins().normalize(JobSpec("encoder", "encoder_compress_target", source(), options=bad))


@pytest.mark.parametrize(
    "field,value",
    [
        ("display_name", "../a"),
        ("display_name", "a\\b"),
        ("display_name", "file:///a"),
        ("size_bytes", True),
        ("size_bytes", 0),
        ("asset_id", "/tmp/secret"),
        ("sha256", "fake"),
    ],
)
def test_invalid_asset(field, value):
    with pytest.raises(ContractError):
        replace(source(), **{field: value})


def test_providers_without_ffmpeg_keep_legacy_caps():
    local = LocalComputeProvider(False)
    assert local.capabilities() == ProviderCapabilities(
        "local", "On this device", False, "local_ffmpeg", "ffmpeg_unavailable"
    )
    image = SimpleNamespace(profile_id="image_to_png", family="image")
    runtime = SimpleNamespace(
        ffmpeg_path=None, all=lambda: [image], encoders=set(), decoders=set(), muxers=set(), demuxers=set()
    )
    local = LocalComputeProvider(False, formats=runtime)
    colab = ColabNotebookProvider()
    registry = ProviderRegistry((local, colab))
    assert registry.resolve("local", "local") is local
    assert registry.resolve("colab_notebook", "manual_handoff") is colab
    assert not hasattr(colab, "submit") and not hasattr(colab, "status")
    assert not local.capabilities().available
    assert local.capabilities().profiles == ("image_to_png",)
    assert local.capabilities().availability == "degraded"
    assert local.capabilities().reason == "ffmpeg_unavailable"
    assert colab.capabilities().availability == "manual"
    for bad in ("remote", None, {}, [], "colab_notebook"):
        with pytest.raises(ContractError):
            registry.resolve(bad, "local")
    with pytest.raises(ContractError):
        ProviderRegistry([local, local])

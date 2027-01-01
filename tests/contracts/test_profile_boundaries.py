"""The local catalogue, installed engines and Colab v2 have different boundaries."""

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from batchconv import handoff
from batchconv.core.errors import ContractError
from batchconv.core.models import AssetRef, JobSpec
from batchconv.formats import FormatRegistry
from batchconv.tools.registry import builtins


def spec(key, name="photo.png"):
    return JobSpec("converter", "convert", AssetRef("a" * 32, name, 64, "b" * 64), key)


def test_local_tools_without_handoff_or_runtime():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
sys.modules["batchconv.handoff"] = None
sys.modules["PIL"] = None
from batchconv.tools.registry import builtins
from batchconv.core.models import AssetRef, JobSpec
tools = builtins()
source = AssetRef("a"*32,"a.mp4",1,"f"*64)
tools.normalize(JobSpec("converter","convert",source,"video_mp4_h264_aac"))
tools.normalize(JobSpec("encoder","encoder_remux",source))
assert "batchconv.compute.colab_handoff" not in sys.modules
""",
        ],
        check=True,
        timeout=8,
    )


def test_changing_portable_list_does_not_change_local_tools(monkeypatch):
    tools = builtins()
    monkeypatch.delitem(handoff.PROFILES, "image_to_png")
    monkeypatch.setitem(handoff.PROFILES, "image_to_untrusted", (".png",))
    assert tools.normalize(spec("image_to_png")).profile_id == "image_to_png"
    with pytest.raises(ContractError, match="invalid_profile"):
        tools.normalize(spec("image_to_untrusted"))


def test_portable_video_does_not_require_installed_ffmpeg(tmp_path):
    request = spec("video_mp4_h264_aac", "movie.mp4")
    tools = builtins()
    tool = tools.resolve("converter", "convert")
    runtime = FormatRegistry(ffmpeg_path=str(tmp_path / "missing"))
    assert not runtime.get(request.profile_id)
    assert tool.requirements(tools.normalize(request)) == "ffmpeg"
    with pytest.raises(ContractError, match="invalid_profile"):
        tool.plan(request, runtime)
    source = {"name": "movie.mp4", "size_bytes": 64, "sha256": "b" * 64}
    assert handoff.converter_item(source, request.profile_id)["job"]["profile_id"] == request.profile_id


def test_catalogue_matches_schema_and_rejects_duplicate_ids():
    from batchconv.tools.converter.profiles import CATALOG, index_profiles

    schema = json.loads(Path("colab/job_manifest_v2.schema.json").read_text())
    item = schema["properties"]["items"]["items"]
    choices = item["properties"]["job"]["oneOf"]
    ids = next(c["properties"]["profile_id"]["enum"] for c in choices if "profile_id" in c["properties"])
    assert set(ids) == set(handoff.PROFILES) <= set(CATALOG)
    for key, extensions in handoff.PROFILES.items():
        assert set(extensions) <= set(CATALOG[key].accepted_input_extensions)
    png = CATALOG["image_to_png"]
    with pytest.raises(TypeError):
        CATALOG["image_to_png"] = png
    with pytest.raises(ValueError, match="duplicate_profile"):
        index_profiles([png, replace(png, engine="ffmpeg")])


def test_local_only_profile_uses_declared_engine(monkeypatch):
    from batchconv.tools.converter import profiles

    request = spec("synthetic_local")
    local_only = replace(profiles.CATALOG["image_to_png"], profile_id=request.profile_id)
    monkeypatch.setattr(profiles, "CATALOG", {**profiles.CATALOG, request.profile_id: local_only})
    tools = builtins()
    assert tools.resolve("converter", "convert").requirements(tools.normalize(request)) == "pillow"
    with pytest.raises(ValueError, match="unsupported_format"):
        handoff.converter_item({"name": "photo.png"}, request.profile_id)


def test_partial_inventory_does_not_mutate_catalogue(monkeypatch):
    from batchconv.tools.converter.profiles import CATALOG

    monkeypatch.setattr(
        "batchconv.formats.detect_ffmpeg_capabilities",
        lambda _: (
            "test-ffmpeg",
            {"libopus", "libvpx-vp9", "aac"},
            {"h264", "aac", "mp3float"},
            {"ogg", "webm"},
            {"mp3", "mov"},
        ),
    )
    runtime = FormatRegistry()
    assert runtime.get("video_webm_vp9_opus")
    assert not runtime.get("video_mp4_h264_aac")
    assert not runtime.get("audio_to_mp3")
    assert runtime.get("audio_to_ogg_opus").accepted_input_extensions == (".mp3", ".m4a")
    assert ".wav" in CATALOG["audio_to_ogg_opus"].accepted_input_extensions
    assert ".wav" in handoff.PROFILES["audio_to_ogg_opus"]


def test_family_imports_preserve_public_format_types_and_order():
    from batchconv import formats
    from batchconv.media.profile import FormatProfile
    from batchconv.tools.converter import audio, video
    from batchconv.tools.converter.image import formats as image
    from batchconv.tools.converter.profiles import CATALOG

    assert formats.FormatProfile is FormatProfile
    assert formats.IMAGE_INPUTS is image.IMAGE_INPUTS
    assert formats.IMAGE_READERS is image.IMAGE_READERS
    assert formats.AUDIO_DEMUXERS is audio.AUDIO_DEMUXERS
    assert formats.AUDIO_INPUT_DECODERS is audio.AUDIO_INPUT_DECODERS
    assert formats.VIDEO_DEMUXERS is video.VIDEO_DEMUXERS
    assert tuple(CATALOG.values()) == image.PROFILES + video.PROFILES + audio.PROFILES
    assert all(isinstance(template, FormatProfile) for template in CATALOG.values())

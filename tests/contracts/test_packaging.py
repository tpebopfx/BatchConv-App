import ast
import json
from pathlib import Path

import pytest

from scripts.check_android_apk import check_modules


def test_apk_contains_media_tree_only():
    paths = {str(p) + "c" for p in Path("batchconv").rglob("*.py")}
    check_modules(paths)
    with pytest.raises(ValueError, match="Missing"):
        check_modules(paths - {"batchconv/media/ffmpeg.pyc"})
    with pytest.raises(ValueError, match="server"):
        check_modules(paths | {"batchconv_server/app.pyc"})


def test_standalone_media_sources_are_current():
    cells = json.loads(Path("colab/BatchConv_Encoder.ipynb").read_text())["cells"]
    worker = next(c for c in cells if c["id"] == "worker")
    assignment = ast.parse("".join(worker["source"])).body[1]
    sources = ast.literal_eval(assignment.value)
    assert {
        "batchconv/media/ffmpeg.py",
        "batchconv/tools/converter/profiles.py",
        "batchconv/media/profile.py",
        "batchconv/tools/converter/ffmpeg_profiles.py",
        "batchconv/tools/converter/audio/__init__.py",
        "batchconv/tools/converter/audio/formats.py",
        "batchconv/tools/converter/video/__init__.py",
        "batchconv/tools/converter/video/formats.py",
        "batchconv/tools/encoder/analysis/__init__.py",
        "batchconv/tools/encoder/analysis/comparison.py",
        "batchconv/tools/encoder/analysis/geometry.py",
        "batchconv/tools/encoder/analysis/source.py",
        "batchconv/tools/encoder/execution/__init__.py",
        "batchconv/tools/encoder/execution/two_pass.py",
        "batchconv/tools/encoder/plan.py",
        "batchconv/tools/encoder/planning/__init__.py",
        "batchconv/tools/encoder/planning/bitrate.py",
        "batchconv/tools/encoder/planning/builder.py",
        "batchconv/tools/encoder/planning/matroska.py",
        "batchconv/tools/encoder/planning/quality.py",
        "batchconv/tools/encoder/planning/target_size.py",
    } <= sources.keys()
    for name, source in sources.items():
        assert not name.startswith(
            (
                "batchconv_server/",
                "batchconv/compute/",
                "batchconv/services/",
                "batchconv/api.",
                "batchconv/api/",
                "batchconv/storage/",
                "batchconv/database.py",
                "batchconv/imports.py",
                "batchconv/requests.py",
                "batchconv/jobs/",
                "batchconv/jobs.",
            )
        )
        origin = Path("colab/encoder_worker.py") if name == "batchconv_encoder_worker.py" else Path(name)
        if name.endswith(".schema.json"):
            origin = Path("colab") / name
        assert source == origin.read_text()

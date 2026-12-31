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
        "batchconv/tools/converter/audio.py",
        "batchconv/tools/encoder/plan.py",
    } <= sources.keys()
    for name, source in sources.items():
        assert not name.startswith(
            ("batchconv_server/", "batchconv/compute/", "batchconv/services/", "batchconv/api.")
        )
        origin = Path("colab/encoder_worker.py") if name == "batchconv_encoder_worker.py" else Path(name)
        if name.endswith(".schema.json"):
            origin = Path("colab") / name
        assert source == origin.read_text()


def test_server_excluded_from_android_sources():
    from configparser import ConfigParser

    config = ConfigParser(interpolation=None)
    config.read("buildozer.spec")
    excluded = config["app"]["source.exclude_dirs"].split(",")
    assert "batchconv_server" in excluded
    assert "cheroot" not in config["app"]["requirements"].lower()


def test_server_audit_rejects_partial_report():
    import re

    import pytest

    from batchconv_server.audit import combined_lock
    from scripts.check_audit import inspect_report

    pins = combined_lock()
    expected = re.findall(r"^([A-Za-z0-9._-]+)==([^ ]+)", pins, re.MULTILINE)
    assert {"cheroot", "pillow", "flask"} <= {name.lower() for name, _ in expected}
    rows = [dict(name=name, version=version, vulns=[]) for name, version in expected]
    assert inspect_report({"dependencies": rows}, pins) == []
    with pytest.raises(ValueError, match="missing dependencies"):
        inspect_report({"dependencies": rows[-3:]}, pins)

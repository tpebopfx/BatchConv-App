"""Check package-relative resources from compiled Python modules on desktop.

Use python -I docs/evidence/s214/bytecode.py from an extracted repository root.
This does not run the Android toolchain or inspect an APK.
"""

import json
import os
import py_compile
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote


def run(src, folder):
    root = folder / "приложение"
    for package in ("batchconv", "ui", "LICENSES/upstream", "colab"):
        for path in (src / package).rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            relative = path.relative_to(src)
            target = root / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            if path.suffix == ".py":
                py_compile.compile(path, str(target) + "c", str(relative), doraise=True)
            else:
                shutil.copyfile(path, target)
    assert not list(root.rglob("*.py"))
    os.chdir(folder)
    sys.path.insert(0, str(root))
    from batchconv.api import create_app
    from batchconv.formats import FormatRegistry
    from batchconv.settings import Settings
    from batchconv.storage.database import HistoryDatabase
    from batchconv.storage.imports import Imports

    settings = Settings.for_android(str(folder / "state"))
    app = create_app(settings, registry=FormatRegistry(ffmpeg_path=str(folder / "missing")))
    manager = app.extensions["batchconv_manager"]
    try:
        for name, module in list(sys.modules.items()):
            if name == "batchconv" or name.startswith("batchconv."):
                path = Path(module.__file__)
                assert path.is_relative_to(root) and path.suffix == ".pyc"
        assert isinstance(manager.database, HistoryDatabase) and isinstance(manager.imports, Imports)
        client = app.test_client()
        assert client.get("/api/dev-config").status_code == 404
        client.environ_base["HTTP_X_APP_TOKEN"] = app.config["APP_TOKEN"]
        assert client.get("/api/history").json["items"] == []
        checks = {"/": "ui/index.html"}
        for asset in (root / "ui").rglob("*"):
            if asset.is_file():
                name = asset.relative_to(root / "ui").as_posix()
                checks["/assets/" + quote(name)] = "ui/" + name
        catalog = json.loads((root / "ui/licenses.json").read_text())
        names = {f for entries in catalog.values() for entry in entries for f in entry["files"]}
        for name in names:
            checks["/license-text/" + quote(name)] = "LICENSES/upstream/" + name
        for url in ("/api/encoder/notebook", "/api/handoffs/colab/notebook"):
            checks[url] = "colab/BatchConv_Encoder.ipynb"
        for url, relative in checks.items():
            with client.get(url) as response:
                assert response.status_code == 200, url
                assert response.data == (src / relative).read_bytes(), relative
        return {
            "modules": len(list((root / "batchconv").rglob("*.pyc"))),
            "resources": len(checks),
            "licenses": len(names),
            "notebook_routes": 2,
        }
    finally:
        manager.close()


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated:
        raise SystemExit("Use python -I without -O")
    original = Path.cwd()
    with TemporaryDirectory() as directory:
        try:
            print(json.dumps(run(original, Path(directory))))
        finally:
            os.chdir(original)

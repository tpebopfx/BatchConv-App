"""Static module graph and actual MIME types required by WebView and Chromium."""

import re
from pathlib import Path

from batchconv.api import create_app
from batchconv.formats import FormatRegistry
from batchconv.settings import Settings

ROOT = Path("ui").resolve()


def test_all_ui_modules_are_local_reachable_and_acyclic(tmp_path):
    html = (ROOT / "index.html").read_text()
    assert re.findall(r"<script[^>]*>", html) == ['<script type="module" src="/assets/app.js">']
    assert '<link rel="stylesheet" href="/assets/style.css">' in html
    app = create_app(Settings(tmp_path), registry=FormatRegistry(ffmpeg_path=str(tmp_path / "absent")))
    client = app.test_client()
    seen = set()

    def visit(path, ancestors):
        assert path.is_relative_to(ROOT)
        assert path not in ancestors, ancestors
        if path in seen:
            return
        seen.add(path)
        with client.get("/assets/" + path.relative_to(ROOT).as_posix()) as response:
            assert response.status_code == 200 and response.data == path.read_bytes()
            assert response.headers["X-Content-Type-Options"] == "nosniff"
            if path.suffix == ".js":
                assert response.mimetype in ("text/javascript", "application/javascript")
                imports = re.findall(r"^import .*? from '([^']+)'", response.text, re.M)
            else:
                assert response.mimetype == "text/css"
                imports = re.findall(r"^@import '([^']+)'", response.text, re.M)
        for name in imports:
            assert name.startswith(("./", "../"))
            visit((path.parent / name).resolve(), ancestors + [path])

    try:
        visit(ROOT / "app.js", [])
        visit(ROOT / "style.css", [])
        assert seen == set(ROOT.rglob("*.js")) | set(ROOT.rglob("*.css"))
    finally:
        app.extensions["batchconv_manager"].close()

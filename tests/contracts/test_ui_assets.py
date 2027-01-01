"""Static module graph and actual MIME types required by WebView and Chromium."""

import json
import re
import subprocess
from pathlib import Path

from batchconv.api import create_app
from batchconv.formats import FormatRegistry
from batchconv.settings import Settings

ROOT = Path("ui").resolve()


def static_dependencies():
    # Parse without running the UI. Include side-effect imports, re-exports,
    # aliases and multiline declarations regardless of quote style.
    scripts = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in ROOT.rglob("*.js")}
    result = subprocess.run(
        [
            "node",
            "--experimental-vm-modules",
            "--input-type=module",
            "-e",
            """
import { readFileSync } from 'node:fs';
import { SourceTextModule } from 'node:vm';
const scripts = JSON.parse(readFileSync(0, 'utf8'));
for (const [identifier, source] of Object.entries(scripts)) {
  scripts[identifier] = new SourceTextModule(source, { identifier }).dependencySpecifiers;
}
console.log(JSON.stringify(scripts));
""",
        ],
        input=json.dumps(scripts),
        text=True,
        capture_output=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_all_ui_modules_are_local_reachable_and_acyclic(tmp_path):
    dependencies = static_dependencies()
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
                imports = dependencies[path.relative_to(ROOT).as_posix()]
            else:
                assert response.mimetype == "text/css"
                imports = re.findall(r"^@import '([^']+)'", response.text, re.M)
        for name in imports:
            assert name.startswith(("./", "../"))
            target = (path.parent / name).resolve()
            assert target.suffix == path.suffix
            modules = ROOT / "js" / "modules"
            if path.is_relative_to(modules) and target.is_relative_to(modules):
                assert path.relative_to(modules).parts[0] == target.relative_to(modules).parts[0], (
                    path,
                    target,
                )
            visit(target, ancestors + [path])

    try:
        visit(ROOT / "app.js", [])
        visit(ROOT / "style.css", [])
        assert seen == set(ROOT.rglob("*.js")) | set(ROOT.rglob("*.css"))
    finally:
        app.extensions["batchconv_manager"].close()

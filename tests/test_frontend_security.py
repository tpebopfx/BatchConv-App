from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def all_scripts():
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted((ROOT / "ui").rglob("*.js")))


def test_frontend_uses_real_api_and_has_no_fake_conversion_path():
    js = all_scripts()
    assert "fetch(`${apiBase}${path}`" in js
    assert "'/api/jobs'" in js
    assert "'/api/archives'" in js
    assert "processCurrentFile" not in js
    assert "estimateFileDurationMs" not in js
    assert ".innerHTML" not in js


def test_web_assets_are_local_and_no_inline_event_handlers():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert "/assets/app.js" in html
    assert "/assets/style.css" in html
    assert "cdn." not in html.lower()
    assert "onclick=" not in html.lower()


def test_android_picker_and_scoped_storage_bridge_are_present():
    bridge = (ROOT / "android_src" / "org" / "batchconv" / "bridge" / "BatchConvBridge.java").read_text(
        encoding="utf-8"
    )
    spec = (ROOT / "buildozer.spec").read_text(encoding="utf-8")
    assert "onShowFileChooser" in bridge
    assert "ACTION_OPEN_DOCUMENT" in bridge
    assert "ContentResolver" in bridge
    assert "openInputStream(uri)" in bridge
    assert "importRoot" in bridge
    assert "MediaStore.Downloads" in bridge
    assert "saveColabHandoff" in bridge
    assert "colabExportsPending" in bridge
    assert '"application/x-ipynb+json".equals(mime)' in bridge
    assert "launchNextExport" in bridge
    assert "exports.accept(requestCode)" in bridge
    assert "request.writeAndClose" in bridge
    assert "retryColabFile" in bridge
    assert "OpenableColumns.SIZE" in bridge
    main = (ROOT / "main.py").read_text(encoding="utf-8")
    assert "setAllowContentAccess(False)" in main
    assert "android.api = 36" in spec
    assert "READ_EXTERNAL_STORAGE" not in spec
    assert "MANAGE_EXTERNAL_STORAGE" not in spec
    assert "installSystemBarInsets" in (
        ROOT / "android_src" / "org" / "batchconv" / "bridge" / "BatchConvWebViewClient.java"
    ).read_text(encoding="utf-8")


def test_progress_uses_semantic_element_compatible_with_strict_csp():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    js = all_scripts()
    assert '<progress class="progress-fill" id="overall-progress"' in html
    assert "overall-progress" in js
    assert ".style.width" not in js


def test_history_cleanup_is_an_explicit_user_action():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    js = all_scripts()
    assert 'id="clear-history"' in html
    assert "DELETE" in js and "/api/history/terminal" in js
    assert "window.confirm" in js


def test_application_version_is_consistent_across_python_and_android_build():
    import re
    import tomllib

    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    spec = (ROOT / "buildozer.spec").read_text(encoding="utf-8")
    assert pyproject["project"]["version"] == __import__("batchconv").__version__
    assert re.search(
        r"^version\s*=\s*" + re.escape(__import__("batchconv").__version__) + r"$", spec, re.MULTILINE
    )


def test_only_project_links_from_an_explicit_android_gesture():
    import re

    folder = ROOT / "android_src/org/batchconv/bridge"
    client = (folder / "BatchConvWebViewClient.java").read_text()
    html = (ROOT / "ui/index.html").read_text()
    links = {"https://github.com/tpebopfx/BatchConv-App", "https://t.me/tpebopfx_live"}
    addresses = (folder / "ProjectLink.java").read_text()
    assert set(re.findall(r'"(https?://[^"]+)"', addresses)) == links | {
        "https://colab.research.google.com/#create=true"
    }
    assert "new Intent(Intent.ACTION_VIEW, Uri.parse(link.url))" in client
    assert set(re.findall(r'href="(https?://[^"]+)"', html)) == links
    assert "request.isForMainFrame()" in client
    assert "request.hasGesture(), request.isRedirect()" in client
    assert "ProjectLink.fromNavigation(value, gesture, redirect)" in client
    assert "handleUrl(url, false, false)" in client
    bridge = (folder / "BatchConvBridge.java").read_text()
    assert "BatchConvWebViewClient.openExternal(activity, ProjectLink.COLAB)" in bridge
    assert '"hideWelcome".equals(key) && ("1".equals(value) || "0".equals(value))' in bridge

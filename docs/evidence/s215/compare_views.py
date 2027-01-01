"""Compare identical Chromium views with the application before the UI split."""

import hashlib
import json
import os
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from batchconv.api import create_app
from batchconv.formats import FormatRegistry
from batchconv.settings import Settings


def views(browser, url):
    results = {}
    for width in (320, 768):
        page = browser.new_page(viewport={"width": width, "height": 812}, reduced_motion="reduce")
        errors = []
        page.on("pageerror", errors.append)
        page.goto(url)
        page.locator("#welcome-continue").click()
        page.wait_for_load_state("networkidle")
        for lang in ("ru", "en"):
            if page.locator("html").get_attribute("lang") != lang:
                page.locator("#language-button").click()
            for theme in ("dark", "light"):
                if page.locator("html").get_attribute("data-theme") != theme:
                    page.locator("#theme-button").click()
                for tab in ("converter", "encoder", "history", "about", "licenses"):
                    page.locator("#about-licenses" if tab == "licenses" else "#tab-" + tab).click()
                    page.locator("#page-" + tab).wait_for()
                    if tab == "licenses":
                        page.locator("#page-licenses details").first.wait_for(state="attached")
                    if tab == "history":
                        page.locator("#history-list .empty-state").wait_for()
                    page.evaluate("window.scrollTo(0,0)")
                    page.evaluate("document.fonts.ready")
                    key = f"{width}-{lang}-{theme}-{tab}"
                    results[key] = hashlib.sha256(page.screenshot(animations="disabled")).hexdigest()
        assert not errors, errors
        page.close()
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        app = create_app(
            Settings.for_desktop(tmp), registry=FormatRegistry(ffmpeg_path=str(Path(tmp) / "none"))
        )
        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            print(json.dumps(views(browser, f"http://127.0.0.1:{server.server_port}"), sort_keys=True))
            browser.close()
        finally:
            server.shutdown()
            server.server_close()
            app.extensions["batchconv_manager"].close()

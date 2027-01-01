"""Chromium check for source and measured output rates, including queue lifecycle."""

import os
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from batchconv.api import create_app
from batchconv.settings import Settings
from scripts.check_fps import make_source
from scripts.ui_addendum import fits
from scripts.ui_check import import_test_bindings, wait_for_state


def exercise(page, url, folder):
    errors = []
    requests = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url) if r.method == "POST" else None)
    page.add_init_script("localStorage.setItem('batchconv.hideWelcome','1')")
    page.goto(url)
    import_test_bindings(page)
    get = page.locator
    expect(get("#supported-inputs")).to_contain_text(".mp4")
    rates = ["2877/100", "2877123/100000", "30000/1001", "jitter"]
    files = []
    for n, rate in enumerate(rates):
        source = folder / f"sample-{n}.mp4"
        make_source(source, rate)
        files.append(source)
    get("#file-input").set_input_files(files)
    inputs = get(".file-fps")
    expect(inputs.nth(0)).to_have_text("Исходник · 28,77 FPS", timeout=30000)
    expect(inputs.nth(1)).to_have_text("Исходник · 28,77123 FPS", timeout=30000)
    expect(inputs.nth(2)).to_have_text("Исходник · 29,970029… FPS (30000/1001)", timeout=30000)
    expect(inputs.nth(3)).to_contain_text("Средняя", timeout=30000)
    expect(inputs.nth(3)).to_contain_text("Номинальная")
    assert page.evaluate(
        "() => [...document.querySelectorAll('.file-fps')].every(n=>n.scrollWidth<=n.clientWidth+1)"
    )
    fits(page)
    get("#language-button").click()
    get("#theme-button").click()
    expect(inputs.nth(0)).to_have_text("Source · 28.77 FPS")
    expect(inputs.nth(1)).to_have_text("Source · 28.77123 FPS")
    expect(inputs.nth(2)).to_have_text("Source · 29.970029… FPS (30000/1001)")
    expect(inputs.nth(3)).to_contain_text("Average")
    expect(inputs.nth(3)).to_contain_text("Nominal")
    fits(page)
    get("#start-button").click()
    expect(get(".output-fps")).to_have_count(4, timeout=120000)
    expect(get(".output-fps").nth(0)).to_have_text("Result · 28.77 FPS")
    expect(get(".output-fps").nth(1)).to_have_text("Result · 28.77123 FPS")
    expect(get(".output-fps").nth(2)).to_contain_text("30000/1001")
    assert requests.count(url + "/api/encoder/analyze") == 4
    assert requests.count(url + "/api/jobs/import") == 4 and url + "/api/jobs" not in requests
    get("#clear-button").click()
    get("#tab-encoder").click()
    metric = get("#encoder-analysis-grid .encoder-metric strong").nth(4)
    get("#encoder-file-input").set_input_files(files[2])
    expect(metric).to_have_text("29.970029… FPS (30000/1001)", timeout=30000)
    get("#encoder-fps").select_option("30")
    expect(get("#fps-hint")).to_be_visible()
    get("#encoder-file-input").set_input_files(files[0])
    expect(metric).to_have_text("28.77 FPS", timeout=30000)
    expect(get("#encoder-fps")).to_have_value("source")
    expect(get("#fps-hint")).not_to_be_visible()
    get("#language-button").click()
    expect(metric).to_have_text("28,77 FPS")
    fits(page)
    get("#encoder-start").click()
    expect(get("#encoder-result")).to_contain_text("Результат · 28,77 FPS", timeout=60000)
    get("#encoder-fps").select_option("25")
    get("#encoder-start").click()
    expect(get("#encoder-result")).to_contain_text("Результат · 25 FPS", timeout=60000)
    expect(metric).to_have_text("28,77 FPS")
    get("#encoder-mode").select_option("encoder_remux")
    expect(get("#encoder-fps")).to_be_disabled()
    expect(get("#encoder-fps")).to_have_value("source")
    get("#encoder-file-input").set_input_files(files[3])
    expect(metric).to_contain_text("Номинальная", timeout=30000)
    fits(page)
    get("#tab-history").click()
    expect(get("#page-history")).to_contain_text("Результат · 25 FPS", timeout=30000)
    get("#tab-converter").click()
    # Delayed completion after removing a row must discard its import, not update the next row.
    page.evaluate("""() => {
        const fetch=window.fetch.bind(window);
        window.fetch=async (url,opts)=>{
          const response=await fetch(url,opts);
          if(url.endsWith('/api/encoder/analyze') && !window.resumeRate)
            await new Promise(resolve=>window.resumeRate=resolve);
          return response;
        };
    }""")
    get("#file-input").set_input_files(files[1])
    wait_for_state(page, "() => !!window.resumeRate")
    get("#clear-button").click()
    get("#file-input").set_input_files(files[0])
    with page.expect_response("**/api/imports/*") as removed:
        page.evaluate("window.resumeRate()")
    assert removed.value.ok
    expect(inputs).to_have_count(1)
    expect(inputs).to_have_text("Исходник · 28,77 FPS", timeout=30000)
    get("#clear-button").click()
    # Probe failure is non-fatal. The original upload still goes through the normal job validation.
    page.route("**/api/encoder/analyze", lambda route: route.fulfill(status=503), times=1)
    get("#file-input").set_input_files(files[0])
    expect(inputs).to_have_text(page.evaluate("t('fps.input',{value:t('common.unknown')})"))
    get("#start-button").click()
    expect(get(".output-fps")).to_have_text("Результат · 28,77 FPS", timeout=60000)
    expect(inputs).to_have_text("Исходник · 28,77 FPS")
    assert not errors, errors
    print("PASS FPS queue, encoder, history, exact fractions, RU/EN, themes, reset, stale and failed probes")


def main():
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        app = create_app(Settings.for_desktop(folder / "data"))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
                try:
                    page = browser.new_page(viewport={"width": 320, "height": 740}, reduced_motion="reduce")
                    exercise(page, f"http://127.0.0.1:{server.server_port}", folder)
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            app.extensions["batchconv_manager"].close()


if __name__ == "__main__":
    main()

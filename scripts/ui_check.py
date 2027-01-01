"""Full browser check with real loopback API, local fixtures and no external uploads."""

import json
import os
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from batchconv.api import create_app
from batchconv.settings import Settings


def import_test_bindings(page):
    """Expose only on the Playwright page, never on the production window."""
    page.evaluate("""async () => {
        const {state, t} = await import('/assets/js/core/state.js');
        const {comparison} = await import('/assets/js/core/format.js');
        const {saveResult} = await import('/assets/js/integrations/exports.js');
        const {loadHistory} = await import('/assets/js/pages/history.js');
        Object.assign(window, {state, t, comparison, saveResult, loadHistory});
    }""")


def wait_for_state(page, predicate, *, arg=None, timeout=30):
    """Poll via the automation protocol. In-page eval is prohibited by the application CSP."""
    deadline = time.monotonic() + timeout
    while not page.evaluate(predicate, arg):
        if time.monotonic() >= deadline:
            raise AssertionError(f"Timed out waiting for {predicate}")
        time.sleep(0.05)


def media(path, *args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", *args, str(path)], check=True)


def check_size_boundaries(page, lang):
    compare = """([a,b,t]) => comparison({
        input: {size_bytes:a}, output:{size_bytes:b}, target_size_bytes:t
    })"""
    for target in (25_000_000, 25_000_019):
        limit = target // 20
        for sign in (-1, 1):
            for distance in (limit - 1, limit, limit + 1):
                text = page.evaluate(compare, [120_000_000, target + sign * distance, target])
                assert ("⚠" in text) == (distance > limit), text
                direction = ("меньше цели", "больше цели") if lang == "ru" else ("under target", "over target")
                assert direction[int(sign > 0)] in text, text
    for delta in (-1234, 1234):
        text = page.evaluate(compare, [120_000_000, 120_000_000 + delta, None])
        assert ("< 0,01%" if lang == "ru" else "< 0.01%") in text, text
        exact = text.replace(",", "").replace("\u00a0", "").replace("\u202f", "")
        assert ("1234 Б" if lang == "ru" else "1234 B") in exact, text
    missing = 'Нет данных' if lang == 'ru' else 'Unavailable'
    for a, b in ((-1, 40), (100, 0), (None, 30), (10, -12), ("20", 10)):
        assert page.evaluate(compare, [a, b, None]) == missing


def exercise(page, base, directory):
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(45000)
    expect.set_options(timeout=45000)
    page.goto(base)
    import_test_bindings(page)
    page.locator("#welcome-continue").click()
    get = page.locator
    expect(get("#supported-inputs")).to_contain_text(".wav")
    expect(get("#empty-queue")).to_be_visible()
    expect(get("#queue-count")).to_have_text("0")
    for a, b in [(0, 100), (100, 100), (None, None), (100000000, 99999999), (100000000, 149520000)]:
        text = page.evaluate("([a,b])=>comparison({input:{size_bytes:a},output:{size_bytes:b}})", [a, b])
        assert not any(x in text for x in ("NaN", "Infinity", "-0"))
        if b == 149520000:
            assert "увеличился" in text and "49,52%" in text
    expect(get("#start-button")).to_be_disabled()
    expect(get("#zip-button")).to_be_disabled()
    media(directory / "Studio.WAV", "sine=d=1")
    media(directory / "Dunes.mp4", "testsrc2=s=320x180:r=24:d=2", "-c:v", "libx264")
    Image.new("RGBA", (160, 90), (140, 20, 60, 125)).save(directory / "Снимок.png")
    (directory / "Skip.xyz").write_text("unsupported")
    select = get("#file-input")
    long_name = "Фото.🦊." * 27 + "mp.v2.png"
    select.set_input_files(
        {"name": long_name, "mimeType": "image/png", "buffer": (directory / "Снимок.png").read_bytes()}
    )
    expect(get(".file-name")).to_have_text(long_name)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    get("#clear-button").click()
    select.set_input_files(directory / "Studio.WAV")
    expect(get("#empty-queue")).to_be_hidden()
    expect(get(".item-profile")).to_have_value("audio_to_flac")
    get(".item-profile").select_option("audio_to_aac")

    def lose_codec(route):
        response = route.fetch()
        result = response.json()
        result["profiles"] = [p for p in result["profiles"] if p["id"] != "audio_to_aac"]
        route.fulfill(response=response, json=result)

    page.route("**/api/formats", lose_codec, times=1)
    page.evaluate("window.batchConvResume()")
    expect(get(".item-profile")).to_have_value("")
    expect(get("#file-list")).to_contain_text("Выбранный профиль недоступен")
    expect(get("#start-button")).to_be_disabled()
    page.evaluate("window.batchConvResume()")
    expect(get(".item-profile")).to_have_value("audio_to_aac")
    select.set_input_files([directory / name for name in ("Снимок.png", "Dunes.mp4", "Skip.xyz")])
    expect(get(".file-card")).to_have_count(4)
    expect(get(".item-profile").nth(2)).to_have_value("video_mp4_h264_aac")
    get(".item-profile").nth(1).select_option("image_to_webp")
    for lang in ("ru", "en"):
        if lang == "en":
            get("#language-button").click()
        for _ in range(2):
            get("#theme-button").click()
            check_size_boundaries(page, lang)
            for tab in ["about", "encoder", "history", "converter"]:
                get("#tab-" + tab).click()
                expect(get("#page-" + tab)).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (lang, tab)
            expect(get(".item-profile").first).to_have_value("audio_to_aac")
    expect(get("#tab-encoder")).to_have_text("Encoder")
    get("#language-button").click()
    get("#converter-provider").select_option("colab")
    expect(get("#start-button")).to_be_hidden()
    expect(get(".item-profile").first).to_have_value("audio_to_aac")
    get("#queue-colab").click()
    expect(get("#queue-handoff")).to_contain_text("BatchConv.json")
    get(".item-profile").nth(1).select_option("image_to_bmp")
    expect(get("#queue-handoff button")).to_have_count(0)
    get("#queue-colab").click()
    fresh = get("#queue-handoff").get_by_text("BatchConv.json", exact=True)
    with page.expect_download() as download:
        fresh.click()
    doc = json.loads(download.value.path().read_text())
    assert doc["items"][1]["job"]["profile_id"] == "image_to_bmp"
    get("#language-button").click()
    expect(get("#queue-handoff button")).to_have_count(0)
    get("#language-button").click()
    get(".item-profile").nth(1).select_option("image_to_webp")
    get("#converter-provider").select_option("local")
    expect(get(".item-profile").first).to_have_value("audio_to_aac")
    # Lose the first POST response after the server accepted it and interrupt polling.
    page.evaluate("""() => {
      const fetch = window.fetch.bind(window);
      window.lostJobId=null;
      window.fetch=async (url,opts)=>{
        const response=await fetch(url,opts);
        if(!window.lostJobId && url.endsWith('/api/jobs') && response.status===202){
          window.lostJobId=(await response.json()).job_id;
          throw new TypeError('disconnected');
        }
        return response;
      };
    }""")
    page.route("**/api/jobs/*", lambda route: route.abort(), times=3)
    get("#start-button").click()
    expect(get("#start-button")).to_be_disabled()
    expect(get("#zip-button")).to_be_enabled()
    assert page.evaluate("window.lostJobId")
    expect(get("#progress-stage")).to_contain_text("Готово 3")
    expect(get("#progress-stage")).to_contain_text("Пропущено 1")
    with page.expect_download() as download:
        get("#zip-button").click()
    with zipfile.ZipFile(download.value.path()) as archive:
        assert {Path(name).suffix for name in archive.namelist()} == {".webp", ".mp4", ".aac"}
        assert archive.testzip() is None
    get("#clear-button").click()
    expect(get("#empty-queue")).to_be_visible()
    select.set_input_files([directory / "Studio.WAV"] * 21)
    expect(get(".file-card")).to_have_count(20)
    expect(get("#skipped")).to_contain_text("1")
    get("#clear-button").click()
    select.set_input_files(directory / "Studio.WAV")
    get(".item-profile").select_option("audio_to_aac")
    select.set_input_files(directory / "Studio.WAV")
    expect(get(".item-profile").first).to_have_value("audio_to_aac")
    expect(get(".item-profile").last).to_have_value("audio_to_flac")
    get(".remove-file").last.click()
    get(".remove-file").last.click()
    expect(get("#empty-queue")).to_be_visible()
    get("#tab-encoder").click()
    large = directory / "portrait.mp4"
    media(large, "testsrc2=s=1440x2560:r=2:d=0.5", "-c:v", "libx264", "-preset", "ultrafast")
    get("#encoder-file-input").set_input_files(large)
    expect(get("#source-pixels")).to_have_text("1440 × 2560")
    expect(get("#target-pixels")).to_have_text("1080 × 1920")
    get("#encoder-resolution").select_option("480p")
    expect(get("#target-pixels")).to_have_text("480 × 854")
    get("#encoder-mode").select_option("encoder_remux")
    expect(get("#encoder-resolution")).to_be_disabled()
    expect(get("#target-pixels")).to_have_text("1440 × 2560")
    get("#encoder-mode").select_option("encoder_compatibility")
    expect(get("#encoder-resolution")).to_have_value("480p")
    get("#clear-source").click()
    expect(get("#source-pixels")).to_have_text("—")
    # Delay selection A after the server prepared its private copy.
    a = directory / "first.mp4"
    a.write_bytes((directory / "Dunes.mp4").read_bytes())
    page.evaluate("""() => {
      const fetch = window.fetch.bind(window);
      let first=true;
      window.fetch=async(url,opts)=>{
        if(first && url.endsWith('/api/encoder/analyze')){
          first=false;
          const response=await fetch(url,opts);
          await new Promise(resolve=>{window.releaseA=resolve});
          return response;
        }
        return fetch(url,opts);
      };
    }""")
    get("#encoder-file-input").set_input_files(a)
    wait_for_state(page, "() => !!window.releaseA", timeout=45)
    get("#encoder-file-input").set_input_files(directory / "Dunes.mp4")
    expect(get("#encoder-analysis-status")).to_have_text("Анализ завершён")
    with page.expect_response("**/api/imports/*") as removed:
        page.evaluate("window.releaseA()")
    assert removed.value.ok
    expect(get("#encoder-analysis-grid")).to_contain_text("Dunes.mp4")
    expect(get("#source-pixels")).to_have_text("320 × 180")
    expect(get("#target-pixels")).to_have_text("320 × 180")
    expect(get("#encoder-resolution option")).to_have_count(1)
    expect(get("#encoder-resolution")).to_have_value("source")
    assert len(list((directory / "data/imports").iterdir())) == 1
    submissions = []
    page.on("request", lambda r: submissions.append(r.url) if r.url.endswith("/api/encoder/jobs") else None)
    get("#encoder-start").evaluate("b=>{b.click();b.click()}")
    expect(get("#encoder-result strong")).to_have_count(1)
    assert len(submissions) == 1
    assert not list((directory / "data/work").iterdir())
    get("#encoder-mode").select_option("encoder_compress_target")
    get("#encoder-target-size").fill("1")
    get("#encoder-start").click()
    expect(get("#encoder-result strong")).to_have_count(2)
    get("#tab-converter").click()
    select.set_input_files(directory / "Studio.WAV")
    get("#converter-provider").select_option("colab")
    get("#pack-video").check()
    with page.expect_response("**/api/handoffs/colab") as packed:
        get("#queue-colab").click()
    items = packed.value.json()["manifest"]["items"]
    assert [i["job"]["type"] for i in items] == ["convert", "encoder_compress_target"]
    expect(get("#queue-handoff")).to_contain_text("BatchConv.json")
    get("#pack-video").uncheck()
    expect(get("#queue-handoff button")).to_have_count(0)
    # A real response arriving after the selection changes must be discarded too.
    page.evaluate("""() => {
      const fetch = window.fetch.bind(window);
      window.fetch=async(url,opts)=>{
        const result=await fetch(url,opts);
        if(url.endsWith('/api/handoffs/colab/notebook')){
          window.fetch=fetch;
          await new Promise(resolve=>{window.releasePair=resolve});
        }
        return result;
      };
    }""")
    get("#queue-colab").click()
    wait_for_state(page,"() => !!window.releasePair")
    get("#language-button").click()
    page.evaluate("window.releasePair()")
    wait_for_state(page,"() => !state.packing")
    expect(get("#queue-handoff button")).to_have_count(0)
    get("#language-button").click()
    get("#converter-provider").select_option("local")
    get("#clear-button").click()
    get("#tab-encoder").click()
    get("#encoder-colab-open").click()
    expect(get("#encoder-handoff")).to_contain_text("BatchConv.ipynb")
    get("#encoder-mode").select_option("encoder_remux")
    expect(get("#encoder-handoff button")).to_have_count(0)
    get("#encoder-colab-open").click()
    with page.expect_download() as download:
        get("#encoder-handoff").get_by_text("BatchConv.json", exact=True).click()
    assert json.loads(download.value.path().read_text())["job"]["type"] == "encoder_remux"
    get("#language-button").click()
    expect(get("#encoder-handoff button")).to_have_count(0)
    expect(get("#encoder-analysis-status")).to_have_text("Analysis complete")
    expect(get("#encoder-result strong")).to_have_count(2)
    get("#tab-history").click()
    expect(get(".history-card")).to_have_count(5)
    page.reload()
    import_test_bindings(page)
    expect(get("#welcome")).to_be_visible()
    expect(get("#welcome-language")).to_have_text("EN")
    get("#welcome-continue").click()
    expect(get("#tab-history")).to_have_text("History")
    assert not errors, errors
    if os.getenv("BATCHCONV_SCREENSHOTS"):
        page.set_viewport_size({"width": 400, "height": 830})
        get("#language-button").click()
        select.set_input_files([directory / name for name in ("Studio.WAV", "Снимок.png", "Dunes.mp4")])
        get(".item-profile").nth(1).select_option("image_to_webp")
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path="docs/converter.png", animations="disabled")
        get("#tab-encoder").click()
        get("#encoder-file-input").set_input_files(directory / "Dunes.mp4")
        expect(get("#encoder-analysis-status")).to_have_text("Анализ завершён")
        page.evaluate("document.querySelector('#encoder-analysis-panel').scrollIntoView()")
        page.screenshot(path="docs/encoder.png", animations="disabled")
        get("#theme-button").click()
        get("#language-button").click()
        get("#tab-history").click()
        expect(get(".history-card")).to_have_count(5)
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path="docs/history.png", animations="disabled")


def check_history_sizes(page, database):
    """Read legacy rows through the real history API, without rewriting stored reports."""
    reports = [
        {"size_reduction_percent": -49.52},
        {"size_reduction_percent": 79.17},
        {"size_reduction_percent": 0},
        {"size_reduction_percent": "25"},
        {"size_reduction_percent": 15, "input": {"size_bytes": 100}, "output": {"size_bytes": 102}},
        {"size_reduction_percent": -30, "input": {"size_bytes": 0}, "output": {"size_bytes": 102}},
        {"size_reduction_percent": 40, "input": {"size_bytes": 100}, "output": {"size_bytes": 0}},
        {},
    ]
    for i, report in enumerate(reports):
        database.upsert_job(
            dict(
                job_id=f"{i:032x}",
                original_name=f"legacy-{i}.mp4",
                job_type="encoder_compatibility",
                profile_id="video_mp4_h264_aac",
                created_at="2025-01-01T00:00:00Z",
                updated_at="2025-01-01T00:00:01Z",
                status="completed",
                stage="completed",
                elapsed_seconds=1,
                output_bytes=102,
                result_metadata=report,
            )
        )
    page.locator("#tab-history").click()
    for lang in ("en", "ru"):
        if page.evaluate("state.lang") != lang:
            page.locator("#language-button").click()
        for _ in range(2):
            page.locator("#theme-button").click()
            page.evaluate("() => loadHistory()")
            cards = page.locator(".history-card")
            texts = [cards.filter(has_text=f"legacy-{i}.mp4").inner_text() for i in range(len(reports))]
            ru = lang == "ru"
            assert ("увеличился на 49,52%" if ru else "increased by 49.52%") in texts[0], texts[0]
            assert ("уменьшился на 79,17%" if ru else "decreased by 79.17%") in texts[1], texts[1]
            assert ("не изменился" if ru else "unchanged") in texts[2], texts[2]
            assert ("увеличился на 2%" if ru else "increased by 2%") in texts[4], texts[4]
            for i in (3, 5, 6):
                assert ("Нет данных" if ru else "Unavailable") in texts[i], texts[i]
            assert cards.filter(has_text="legacy-7.mp4").locator(".history-copy span").count() == 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for i, report in enumerate(reports):
        assert database.get_job(f"{i:032x}")["result_metadata"] == report


def exercise_bridge_contract(browser, base, app, directory):
    """Browser-side contract check only. This does not run Java, SAF or MediaStore."""
    page = browser.new_page(viewport={"width": 320, "height": 760})
    try:
        page.add_init_script(
            """
            window.events=[];
            window.AndroidBridge={
                getPreference:key=>localStorage.getItem("test."+key)||"",
                setPreference:(key,value)=>localStorage.setItem("test."+key,value),
                getApiToken:()=>"""
            + json.dumps(app.config["APP_TOKEN"])
            + """,
                uiReady:()=>{window.events.push("ready");document.documentElement.dataset.bridgeReady="true"},
                saveColabHandoff:(json,book)=>{
                  window.pair=[json,book];
                  window.batchConvHandoffSaved(false, true, false, false);
                },
                retryColabFile:(isJson,content)=>{
                  window.events.push(["retry",isJson,content===window.pair[isJson ? 0 : 1]]);
                  window.batchConvHandoffSaved(false,isJson,!isJson,false);
                },
                openColabNotebook:()=>window.events.push("opened"),
                exportResult:(id,name,mime)=>window.events.push([name,mime])
            };
            """
        )
        page.goto(base)
        import_test_bindings(page)
        page.locator("#welcome-continue").click()
        expect(page.locator("html")).to_have_attribute("data-bridge-ready", "true")
        assert "ready" in page.evaluate("events")
        page.locator("#converter-provider").select_option("colab")
        page.locator("#file-input").set_input_files(directory / "Снимок.png")
        page.locator("#queue-colab").click()
        buttons = page.locator("#queue-handoff button")
        expect(buttons.last).to_be_disabled()
        expect(buttons.first).to_have_text("Сохранить недостающий блокнот")
        page.locator("#language-button").click()
        expect(buttons.first).to_have_text("Save missing notebook")
        expect(page.locator("#queue-handoff")).to_contain_text("previous pair")
        retry = buttons.first
        retry.click()
        assert page.evaluate("events.at(-1)") == ["retry", False, True]
        # Retry used the unchanged bytes of the original pair. A language
        # change must not present the old pair as current after saving it.
        expect(buttons).to_have_count(0)
        # Invert which document was saved. The already-saved one must never be requested again.
        page.evaluate("""() => {
            AndroidBridge.saveColabHandoff=(json,book)=>{
                window.pair=[json,book];
                window.batchConvHandoffSaved(false,false,true,false);
            };
        }""")
        page.locator("#queue-colab").click()
        expect(buttons.first).to_have_text("Save missing JSON")
        expect(buttons.last).to_be_disabled()
        buttons.first.click()
        assert page.evaluate("events.at(-1)") == ["retry", True, True]
        expect(buttons.last).to_be_enabled()
        page.evaluate(
            "() => { AndroidBridge.saveColabHandoff=()=>window.batchConvHandoffSaved(false,false,false,true); }"
        )
        page.locator("#queue-colab").click()
        expect(page.locator("#queue-handoff")).to_contain_text("Save cancelled")
        expect(buttons.last).to_be_disabled()
        page.evaluate("() => { AndroidBridge.saveColabHandoff=()=>{throw Error('provider unavailable')}; }")
        buttons.first.click()
        expect(page.locator("#queue-handoff")).to_contain_text("Could not save the file")
        assert not page.evaluate("state.packing")
        assert "opened" not in page.evaluate("events")
        page.evaluate("""() => {
            for(const name of ["frame.jpg","prev.mp3","prev.ogg","silent.mkv"])saveResult("checked",name);
        }""")
        assert page.evaluate("events.slice(-4)") == [
            ["frame.jpg", "image/jpeg"],
            ["prev.mp3", "audio/mpeg"],
            ["prev.ogg", "audio/ogg"],
            ["silent.mkv", "video/x-matroska"],
        ]
    finally:
        page.close()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        app = create_app(Settings.for_desktop(directory / "data"))
        with make_server("127.0.0.1", 0, app, threaded=True) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
                    try:
                        page = browser.new_page(viewport={"width": 320, "height": 760})
                        base = f"http://127.0.0.1:{server.server_port}"
                        exercise(page, base, directory)
                        exercise_bridge_contract(browser, base, app, directory)
                        check_history_sizes(page, app.extensions["batchconv_manager"].database)
                    finally:
                        browser.close()
            finally:
                server.shutdown()
                worker.join()
                app.extensions["batchconv_manager"].close()
    print(
        "PASS: RU/EN, themes, 320px, queue, ZIP, two encodes, manual handoff, history, codec loss, JS bridge contract"
    )


if __name__ == "__main__":
    main()

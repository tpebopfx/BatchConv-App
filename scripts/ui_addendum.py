"""Headless UI checks for the owner addendum to specification 3.0."""

import json
import os
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from batchconv.api import create_app
from batchconv.settings import Settings
from scripts.ui_check import media

LINKS = ["https://github.com/tpebopfx/BatchConv-App", "https://t.me/tpebopfx_live"]


def check_links(block, native=False):
    expect(block.locator("a.social")).to_have_count(2)
    for i, url in enumerate(LINKS):
        link = block.locator("a.social").nth(i)
        expect(link).to_have_attribute("href", url)
        expect(link.locator("svg")).to_be_visible()
        assert link.get_attribute("target") == (None if native else "_blank")
        assert "noreferrer" in link.get_attribute("rel")


def fits(page):
    issues = page.evaluate("""() => {
        const scope = document.querySelector('dialog[open]') || document;
        const out = [];
        if(document.documentElement.scrollWidth>innerWidth)out.push("page");
        for(const n of scope.querySelectorAll("a, button, label, summary, pre, h1, h2, p, strong, input, select")) {
            const r=n.getBoundingClientRect();
            if(!r.width || !r.height || getComputedStyle(n).visibility!=="visible")continue;
            if(r.left< -1 || r.right>innerWidth+1 || (n.clientWidth && n.scrollWidth>n.clientWidth+1))
                out.push([n.id||n.innerText.slice(0,35),n.clientWidth,n.scrollWidth]);
        }
        return out;
    }""")
    assert not issues, issues


def capture(page, name):
    if path := os.getenv("BATCHCONV_ADDENDUM_SHOTS"):
        # Wait for the specified CSS entrance, then freeze transient effects in the screenshot.
        page.evaluate(
            "() => Promise.all(document.getAnimations().filter(a=>a.playState==='running' && a.effect.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{})))"
        )
        page.screenshot(path=str(Path(path) / (name + ".png")), animations="disabled")


def exercise(browser, url, tmp):
    page = browser.new_page(viewport={"width": 320, "height": 720}, reduced_motion="reduce")
    get = page.locator
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda r: (
            errors.append("unexpected network")
            if not r.url.startswith((url + "/", "blob:", "data:"))
            else None
        ),
    )
    page.goto(url)
    expect(get("#welcome")).to_be_visible()
    assert get("#welcome").evaluate("n=>getComputedStyle(n).animationName") == "none"
    for language in ("ru", "en"):
        expect(get("html")).to_have_attribute("lang", language)
        for theme in ("dark", "light"):
            expect(get("html")).to_have_attribute("data-theme", theme)
            check_links(get("#welcome"))
            fits(page)
            get("#welcome-theme").click()
        get("#welcome-language").click()
    page.keyboard.press("Escape")
    expect(get("#welcome")).not_to_be_visible()
    page.reload()
    expect(get("#welcome")).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 790})
    page.emulate_media(reduced_motion="no-preference")
    capture(page, "welcome")
    get("#hide-welcome").check()
    get("#welcome-continue").click()
    page.reload()
    expect(get("#supported-inputs")).to_contain_text(".wav")
    expect(get("#welcome")).not_to_be_visible()
    get("#open-menu").click()
    capture(page, "drawer")
    expect(get("#side-menu")).to_be_visible()
    check_links(get("#side-menu"))
    page.mouse.click(378, 260)
    expect(get("#side-menu")).not_to_be_visible()
    get("#open-menu").click()
    page.keyboard.press("Escape")
    expect(get("#open-menu")).to_be_focused()
    get("#open-menu").click()
    page.route("**/assets/licenses.json", lambda route: route.fulfill(status=503), times=1)
    get("#menu-licenses").click()
    expect(get("#side-menu")).not_to_be_visible()
    expect(get("#license-retry")).to_be_visible()
    get("#license-retry").click()
    expect(get("#license-count")).to_have_text("46")
    capture(page, "licenses")
    get("#license-filter").fill("pillow")
    expect(get("#license-count")).to_have_text("1")
    page.route("**/license-text/*", lambda route: route.fulfill(status=503), times=1)
    get(".license-card:visible summary").click()
    expect(get(".license-card[open] .license-text")).to_have_attribute("data-i18n", "licenses.retryText")
    get(".license-card:visible summary").click()
    get(".license-card:visible summary").click()
    expect(get(".license-card[open] pre")).to_contain_text("Python Imaging Library")
    capture(page, "notice")
    get("#language-button").click()
    expect(get("#page-licenses h1")).to_have_text("Licenses")
    expect(get(".license-card[open] pre")).to_contain_text("Python Imaging Library")
    get("#theme-button").click()
    capture(page, "notice-light")
    get(".license-card:visible summary").click()
    get("#license-filter").fill("zzzzzzz")
    expect(get("#license-count")).to_have_text("0")
    expect(get("#license-status")).to_contain_text("No matches")
    get("#license-filter").fill("")
    for width in (320, 768):
        page.set_viewport_size({"width": width, "height": 760})
        page.emulate_media(reduced_motion="reduce")
        for _ in range(2):
            for _ in range(2):
                fits(page)
                get("#open-menu").click()
                fits(page)
                check_links(get("#side-menu"))
                get("#side-menu [data-dismiss]").click()
                get("#theme-button").click()
            get("#language-button").click()
    page.set_viewport_size({"width": 320, "height": 700})
    for card in get(".license-card").all():
        card.locator("summary").click()
        expect(card).to_have_attribute("data-loaded", "ready")
        assert card.locator("pre").count() > 0
        fits(page)
        card.locator("summary").click()
    get("#open-menu").click()
    get('.side-nav [data-tab="about"]').click()
    check_links(get("#page-about"))
    get("#show-welcome").check()
    page.reload()
    expect(get("#welcome")).to_be_visible()
    page.mouse.click(4, 4)
    expect(get("#welcome")).not_to_be_visible()
    get("#tab-encoder").click()
    src = tmp / "demo.mp4"
    media(src, "testsrc2=s=2560x1440:r=2:d=0.5", "-c:v", "libx264", "-preset", "ultrafast")
    get("#encoder-file-input").set_input_files(src)
    expect(get("#source-pixels")).to_have_text("2560 × 1440")
    expect(get("#target-pixels")).to_have_text("1920 × 1080")
    assert get("#encoder-resolution option").evaluate_all("nodes=>nodes.map(n=>n.value)") == [
        "source",
        "1080p",
        "720p",
        "480p",
        "360p",
    ]
    get("#encoder-resolution").select_option("720p")
    get("#open-menu").click()
    get("#menu-licenses").click()
    get("#tab-encoder").click()
    expect(get("#target-pixels")).to_have_text("1280 × 720")
    expect(get("#encoder-resolution")).to_have_value("720p")
    fits(page)
    page.set_viewport_size({"width": 390, "height": 790})
    page.evaluate("document.getElementById('encoder-mode').closest('.panel').scrollIntoView()")
    capture(page, "resolution")
    for w, h, preset, output in (
        (1306, 734, "720p", "1280 × 720"),
        (734, 1306, "720p", "720 × 1280"),
        (1367, 767, "source", "1366 × 766"),
        (734, 734, "480p", "480 × 480"),
        (4096, 2, "source", "4096 × 2"),
    ):
        clip = tmp / f"unusual-{w}-{h}.mkv"
        media(clip, f"testsrc=s={w}x{h}:r=2:d=1", "-pix_fmt", "yuv444p", "-c:v", "ffv1", "-threads", "1")
        get("#encoder-file-input").set_input_files(clip)
        expect(get("#source-pixels")).to_have_text(f"{w} × {h}")
        select = get("#encoder-resolution")
        if h == 2:
            expect(select.locator("option")).to_have_count(1)
            expect(select).to_be_disabled()
        else:
            select.select_option(preset)
        expect(get("#target-pixels")).to_have_text(output)
        fits(page)
    print("PASS unusual source sizes, orientation, odd dimensions and infeasible preset filtering")
    assert not errors, errors
    page.close()
    print(
        "PASS welcome persistence, drawer, exact links, 46 license cards, RU/EN, both themes, 320/768, size selection"
    )


def native(browser, app, urls):
    # Only the JS contract is simulated. No claim about Activity, intents or device preferences.
    preferences = {}
    for i, url in enumerate(urls):
        page = browser.new_page()
        page.add_init_script(
            """window.values="""
            + json.dumps(preferences)
            + """;
        window.AndroidBridge={
            getPreference:k=>window.values[k]||"",setPreference:(k,v)=>{window.values[k]=v},
            uiReady:()=>document.documentElement.dataset.bridgeReady="true",getApiToken:()=>"""
            + json.dumps(app.config["APP_TOKEN"])
            + """};"""
        )
        page.goto(url)
        expect(page.locator("html")).to_have_attribute("data-bridge-ready", "true")
        if i == 0:
            check_links(page.locator("#welcome"), native=True)
            page.locator("#hide-welcome").check()
            preferences = page.evaluate("window.values")
            assert preferences["hideWelcome"] == "1"
        else:
            expect(page.locator("#welcome")).not_to_be_visible()
            assert page.evaluate("localStorage.getItem('batchconv.hideWelcome')") is None
        page.close()
    print("PASS preference restored via simulated Android bridge on a different loopback port")


def failed_preferences(browser, app, url):
    for native in (False, True):
        page = browser.new_page()
        page.add_init_script("""
            localStorage.setItem("batchconv.lang","unknown");
            localStorage.setItem("batchconv.theme","unknown");
            Storage.prototype.setItem=()=>{throw Error("write denied")};
        """)
        if native:
            page.add_init_script("""window.AndroidBridge={
                getPreference:()=>"",setPreference:()=>{},uiReady:()=>{},
                getApiToken:()=>""" + json.dumps(app.config["APP_TOKEN"]) + "}")
        page.goto(url)
        expect(page.locator("#welcome")).to_be_visible()
        page.locator("#welcome-language").click()
        page.locator("#welcome-theme").click()
        page.locator("#hide-welcome").click()
        expect(page.locator("#hide-welcome")).not_to_be_checked()
        expect(page.locator("#show-welcome")).to_be_checked()
        expect(page.locator("html")).to_have_attribute("lang", "ru")
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        expect(page.locator("#toast")).to_contain_text("Не удалось сохранить")
        page.reload()
        expect(page.locator("#welcome")).to_be_visible()
        page.close()
    print("PASS invalid saved settings and failed writes on desktop and simulated Android")


def main():
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        app = create_app(Settings.for_desktop(tmp / "data"))
        servers = [make_server("127.0.0.1", 0, app, threaded=True) for _ in range(2)]
        urls = [f"http://127.0.0.1:{s.server_port}" for s in servers]
        for s in servers:
            threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
                try:
                    exercise(browser, urls[0], tmp)
                    native(browser, app, urls)
                    failed_preferences(browser, app, urls[0])
                finally:
                    browser.close()
        finally:
            for s in servers:
                s.shutdown()
                s.server_close()
            app.extensions["batchconv_manager"].close()


if __name__ == "__main__":
    main()

"""Run a local Chromium acceptance pass with real FFmpeg and a paced first pass."""

import json
import os
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from batchconv.api import create_app
from batchconv.jobs import runner
from batchconv.services.notifications import NotificationMonitor
from batchconv.settings import Settings
from scripts.ui_check import import_test_bindings, media, wait_for_state


def check_language(page, messages):
    get = page.locator
    for name in ("converter", "encoder", "history", "about"):
        expect(get("#tab-" + name)).to_have_text(messages["nav." + name])
    expect(get("#encoder-analysis-status")).to_have_text(messages["encoder.ready"])
    expect(get("#encoder-mode-description")).to_have_text(messages["encoderTargetNote"])
    for node in get("#page-encoder label[data-i18n], #page-encoder option[data-i18n]").all():
        expect(node).to_have_text(messages[node.get_attribute("data-i18n")])
    keys = [
        "file",
        "size",
        "encoder.resolution",
        "encoder.codec",
        "encoder.frameRate",
        "encoder.duration",
        "encoder.bitDepth",
        "encoder.orientation",
        "tracks",
        "subs",
    ]
    expect(get(".encoder-metric span")).to_have_text([messages[k] for k in keys])


def check_encoder(page, root, manager):
    get = page.locator
    messages = json.loads(Path("ui/messages.json").read_text())
    clip = root / "motion.mp4"
    media(clip, "testsrc2=s=480x270:r=25:d=10", "-c:v", "libx264", "-preset", "veryfast")
    get("#tab-encoder").click()
    get("#encoder-file-input").set_input_files(clip)
    expect(get("#encoder-analysis-status")).to_have_text(messages["ru"]["encoder.ready"])
    get("#encoder-mode").select_option("encoder_compress_target")
    get("#encoder-target-size").fill("1")
    check_language(page, messages["ru"])
    get("#language-button").click()
    check_language(page, messages["en"])
    print("PASS QA-101 language, analysis, mode, settings, navigation", flush=True)

    # Throttle reads for the test fixture to keep a real FFmpeg process open during browser events.
    run = runner.run_ffmpeg

    def paced(*args, **kwargs):
        if kwargs.get("progress_offset") == 0:
            cmd = list(kwargs["command_override"])
            cmd.insert(cmd.index("-i"), "-re")
            kwargs["command_override"] = cmd
        return run(*args, **kwargs)

    attempts = []
    page.on("request", lambda r: attempts.append(r.method) if r.url.endswith("/api/encoder/jobs") else None)
    with patch.object(runner, "run_ffmpeg", paced):
        get("#encoder-start").evaluate("b=>{b.click();b.click()}")
        wait_for_state(page, "() => state.encoder.progress>0 && state.encoder.can_pause")
        jid = page.evaluate("state.encoder.jobId")
        assert attempts == ["POST"] and list(manager._jobs) == [jid]
        assert [p.name for p in (root / "data/work").iterdir()] == [jid]
        print("PASS QA-051 one POST, one job and one working directory", flush=True)
        job = manager._jobs[jid]
        process = job["process"]
        get("#encoder-pause").click()
        expect(get("#encoder-pause")).to_have_text(messages["en"]["resume"])
        assert job["paused_stage"] == "encoding_pass1" and process.poll() is None
        percent = get("#encoder-progress").evaluate("e=>e.value")
        assert 0 < percent <= 50
        eta = job["eta_seconds"]
        get("#language-button").click()
        expect(get("#encoder-pause")).to_have_text(messages["ru"]["resume"])
        expect(get("#encoder-progress-stage")).to_have_text(messages["ru"]["paused"])
        assert percent == get("#encoder-progress").evaluate("e=>e.value")
        time.sleep(2.0)
        assert job["eta_seconds"] == eta and job["process"] is process
        assert page.evaluate("state.encoder.jobId") == jid
        get("#encoder-pause").click()
        wait_for_state(page, "v => state.encoder.progress>v && state.encoder.can_pause", arg=percent)
        with manager._lock:
            assert job["stage"] == "encoding_pass1" and job["process"] is process
            elapsed = job["elapsed_seconds"]
            active = time.monotonic() - job["started_monotonic"] - job["total_paused_seconds"]
            assert job["total_paused_seconds"] >= 2 and 0 <= active - elapsed < 2
            assert abs(job["eta_seconds"] - elapsed * (100 / job["progress"] - 1)) < 0.01
        print("PASS QA-057 pass 1, same PID, paused time excluded from ETA", flush=True)
        get("#language-button").click()
        expect(get("#encoder-result strong")).to_have_count(1)
        expect(get("#encoder-start")).to_have_text(messages["en"]["common.retryJob"])
        expect(get("#encoder-progress-value")).to_have_text("100%")
        get("#language-button").click()
        expect(get("#encoder-start")).to_have_text(messages["ru"]["common.retryJob"])
        expect(get("#encoder-progress-value")).to_have_text("100%")
        expect(get("#attempt-note")).to_have_text(messages["ru"]["completed"])
        assert page.evaluate("state.encoder.jobId") == jid and attempts == ["POST"]
        print("PASS QA-102 EN to RU while paused and after completion, no restart", flush=True)
        get("#encoder-start").click()
        expect(get("#encoder-pause")).to_be_enabled()
        get("#encoder-pause").click()
        expect(get("#encoder-pause")).to_have_text(messages["ru"]["resume"])
        jid2 = page.evaluate("state.encoder.jobId")
        assert jid2 != jid
        process = manager._jobs[jid2]["process"]
        assert process.poll() is None
        expect(get("#encoder-start")).to_be_disabled()
        get("#encoder-cancel").click()
        expect(get("#encoder-start")).to_be_enabled()
        expect(get("#encoder-start")).to_have_text(messages["ru"]["common.retryJob"])
        assert manager._jobs[jid2]["status"] == "cancelled" and process.poll() is not None
        assert attempts == ["POST", "POST"] and not list((root / "data/work").iterdir())
        print("PASS QA-058 cancelled paused process, retry enabled", flush=True)


def check_partial(page, root):
    get = page.locator
    get("#tab-converter").click()
    good = [root / f"color{n}.png" for n in range(3)]
    for n, path in enumerate(good):
        Image.new("RGB", (160, 100), (45 * n, 50, 95)).save(path)
    corrupt = root / "broken.png"
    corrupt.write_bytes(b"broken image")
    get("#file-input").set_input_files([*good, corrupt, root / "motion.mp4"])
    expect(get(".file-card")).to_have_count(5)
    get("#start-button").click()
    wait_for_state(
        page,
        "() => state.items.filter(i=>i.status==='completed').length === 3 && state.items.some(i=>i.status==='failed') && state.items[4].can_cancel",
    )
    get("#cancel-button").click()
    expect(get("#zip-button")).to_be_enabled()
    for text in ("Готово 3", "Ошибка 1", "Отменено 1"):
        expect(get("#progress-stage")).to_contain_text(text)
    with page.expect_download() as download:
        get("#zip-button").click()
    with zipfile.ZipFile(download.value.path()) as archive:
        assert len(archive.namelist()) == 3 and archive.testzip() is None
        assert {Path(x).stem for x in archive.namelist()} == {p.stem for p in good}
    print(
        "PASS QA-065 three successes, one error, one cancellation, ZIP has exactly three results", flush=True
    )


def check_removed_job(page, manager):
    """History can be cleared between the worker's cancellation and the next UI poll."""
    get = page.locator
    get("#tab-encoder").click()
    get("#encoder-start").click()
    expect(get("#encoder-pause")).to_be_enabled()
    get("#encoder-pause").click()
    wait_for_state(page, "() => state.encoder.can_resume")
    key = page.evaluate("state.encoder.jobId")
    # Delay one read without replacing the API's response or blocking other requests.
    page.evaluate("""() => {
        const send = window.fetch;
        window.fetch = async (url, options) => {
            if (new URL(url, location.href).pathname === '/api/jobs/' + state.encoder.jobId) {
                window.fetch = send;
                await new Promise(resolve => window.resumePoll = resolve);
            }
            return send(url, options);
        };
    }""")
    wait_for_state(page, "() => !!window.resumePoll")
    get("#encoder-cancel").click()
    deadline = time.monotonic() + 15
    while manager.status(key)["status"] != "cancelled":
        assert time.monotonic() < deadline
        time.sleep(0.03)
    get("#tab-history").click()
    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_response("**/api/history/terminal") as response:
        get("#clear-history").click()
    assert response.value.status == 200 and not manager.has_job(key)
    page.evaluate("window.resumePoll()")
    wait_for_state(page, "() => !state.encoder.busy")
    get("#tab-encoder").click()
    expect(get("#encoder-pause")).to_be_disabled()
    expect(get("#encoder-cancel")).to_be_disabled()
    expect(get("#encoder-start")).to_be_enabled()
    expect(get("#encoder-progress-stage")).to_have_text(page.evaluate("t('failed')"))
    expect(get("#encoder-progress-value")).to_have_text("—")
    assert page.evaluate("state.encoder.error === 'job_not_found' && !state.encoder.reconnecting")
    print("PASS cleared job during status poll, no stale controls, retry available", flush=True)


def check_access(page):
    # Test rendered controls with the queue and encoder populated, including off-screen controls.
    get = page.locator
    variants = set()
    for _ in range(2):
        for _ in range(2):
            for tab in ("history", "about", "encoder", "converter"):
                get("#tab-" + tab).click()
                expect(get("#page-" + tab)).to_be_visible()
                if tab == "history":
                    expect(get(".history-card").first).to_be_visible()
                variants.add(
                    (
                        *page.evaluate(
                            "[document.documentElement.lang,document.documentElement.dataset.theme]"
                        ),
                        tab,
                    )
                )
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                errors = page.evaluate("""() => {
                  const issues=[];
                  for (const n of document.querySelectorAll('button, a[href], label, h1, h2, .tab, select, input')) {
                    const rect = n.getBoundingClientRect();
                    if (!rect.width || !rect.height || getComputedStyle(n).visibility !== 'visible') continue;
                    const name = n.id||n.innerText.trim().slice(0,32)||n.tagName;
                    if(rect.left < -1 || rect.right > innerWidth+1) issues.push([name,"outside viewport"]);
                    if(n.clientWidth && n.scrollWidth > n.clientWidth+1) issues.push([name,"clipped width"]);
                    // A heading can paint beyond its line box. Inspect actual text and clipping ancestors.
                    if(n.clientHeight && n.scrollHeight > n.clientHeight+1) {
                      const range=document.createRange();
                      range.selectNodeContents(n);
                      const text=range.getBoundingClientRect();
                      for(let box=n;box && box!==document.body;box=box.parentElement) {
                        const r=box.getBoundingClientRect();
                        if(getComputedStyle(box).overflowY!=="visible" && (text.bottom>r.bottom+1 || text.top<r.top-1))
                          issues.push([name,"clipped height"]);
                      }
                      if(n.nextElementSibling && n.nextElementSibling.getBoundingClientRect().top < text.bottom-1)
                        issues.push([name,"text overlap"]);
                    }
                    if (n.matches('button:enabled,a[href]')) {
                      n.scrollIntoView({block:'center',behavior:'instant'});
                      const b = n.getBoundingClientRect();
                      const hit = document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);
                      if(!n.contains(hit)) issues.push([name,"obscured"]);
                    }
                  }
                  return issues;
                }""")
                assert not errors, (tab, errors)
            get("#theme-button").click()
        get("#language-button").click()
    assert len(variants) == 16
    print("PASS QA-105 320px, 16 tab/language/theme views, button hit testing and text overflow", flush=True)


def check_background_controls(page, root, app):
    """A simulated native sink controls the real worker while submission two is in flight."""
    page.add_init_script("""
        window.prompts = 0;
        window.cancelled = "";
        window.AndroidBridge = {
            getPreference: () => "", uiReady: () => {},
            getApiToken: () => """ + json.dumps(app.config["APP_TOKEN"]) + """,
            requestJobNotifications: () => { window.prompts++; },
            cancelledBatchJob: () => window.cancelled,
        };
        const send = window.fetch;
        window.sent = 0;
        window.fetch = async (path, options) => {
            if (options?.method === "POST" && ["/api/jobs","/api/jobs/import"].includes(new URL(path).pathname)) {
                if (++window.sent === 2) await new Promise(resolve => window.releaseUpload = resolve);
            }
            return send(path, options);
        };
    """)
    page.reload()
    import_test_bindings(page)
    get = page.locator
    get("#welcome-continue").click()
    get("#file-input").set_input_files([root / "motion.mp4", root / "motion.mp4", root / "color0.png"])
    get("#start-button").click()
    wait_for_state(page, "() => window.releaseUpload && state.items[0].can_pause")
    assert page.evaluate("window.prompts") == 1
    service = app.extensions["batchconv_service"]
    sink = Mock()
    monitor = NotificationMonitor(service, sink)
    jid = page.evaluate("state.items[0].jobId")
    sink.takeAction.return_value = "pause"
    assert monitor.refresh()
    sink.takeAction.assert_called_once_with(jid)
    wait_for_state(page, "() => state.items[0].can_resume")
    assert sink.present.call_args.args[:3] == (jid, "converter", "paused")
    sink.takeAction.return_value = "resume"
    monitor.refresh()
    wait_for_state(page, "() => state.items[0].can_pause")
    sink.takeAction.return_value = "cancel"
    monitor.refresh()
    sink.cancelSeries.assert_called_once_with(jid)
    page.evaluate("id => {window.cancelled = id; window.releaseUpload(); window.batchConvResume()}", jid)
    wait_for_state(page, "() => !state.running && state.items.every(i => i.status === 'cancelled')")
    assert page.evaluate("window.sent") == 2
    assert not monitor.refresh()
    get("#clear-button").click()
    get("#file-input").set_input_files(root / "color0.png")
    get("#start-button").click()
    wait_for_state(page, "() => !state.running && state.items[0].status === 'completed'")
    assert page.evaluate("window.sent") == 3
    print("PASS native pause/resume, cancel during submission, skipped tail and isolated next batch")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        app = create_app(Settings.for_desktop(root / "data"))
        manager = app.extensions["batchconv_manager"]
        with make_server("127.0.0.1", 0, app, threaded=True) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
                    try:
                        page = browser.new_page(viewport={"width": 320, "height": 760})
                        errors = []
                        page.on("pageerror", lambda err: errors.append(str(err)))
                        expect.set_options(timeout=20000)
                        page.goto(f"http://127.0.0.1:{server.server_port}")
                        import_test_bindings(page)
                        page.locator("#welcome-continue").click()
                        expect(page.locator("#supported-inputs")).to_contain_text(".wav")
                        check_encoder(page, root, manager)
                        # Keep the last item alive until the first four server states have reached the UI.
                        real_popen = subprocess.Popen

                        def pace_converter(command, *args, **kwargs):
                            if isinstance(command, list) and "-progress" in command and "-i" in command:
                                command = list(command)
                                command.insert(command.index("-i"), "-re")
                            return real_popen(command, *args, **kwargs)

                        with patch.object(subprocess, "Popen", pace_converter):
                            check_partial(page, root)
                        check_access(page)
                        with patch.object(subprocess, "Popen", pace_converter):
                            check_removed_job(page, manager)
                        with patch.object(subprocess, "Popen", pace_converter):
                            check_background_controls(page, root, app)
                        assert not errors, errors
                    finally:
                        browser.close()
            finally:
                server.shutdown()
                worker.join()
                manager.close()


if __name__ == "__main__":
    main()

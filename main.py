"""BatchConv entry point. Android launches Kivy + a loopback Flask server + a hardened WebView."""

from __future__ import annotations

import json
import threading
import time
from http.client import HTTPConnection
from pathlib import Path


def run_desktop() -> None:
    from batchconv.api import create_app
    from batchconv.database import HistoryDatabase
    from batchconv.formats import FormatRegistry
    from batchconv.jobs import JobManager
    from batchconv.settings import Settings

    settings = Settings.for_desktop()
    registry = FormatRegistry()
    database = HistoryDatabase(settings.database_path)
    manager = JobManager(settings, registry, database)
    app = create_app(settings, registry=registry, database=database, manager=manager)
    try:
        app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False, threaded=True)
    finally:
        manager.close()


def run_android() -> None:
    from android.runnable import Runnable
    from kivy.app import App
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from werkzeug.serving import make_server

    from batchconv.api import create_app
    from batchconv.settings import Settings

    class BatchConvAndroidApp(App):
        title = "BatchConv"

        def build(self):
            Window.clearcolor = (0.035, 0.035, 0.045, 1)
            self.root_box = BoxLayout(orientation="vertical", padding=dp(24), spacing=dp(12))
            self.title_label = Label(
                text="[b]BatchConv[/b]", markup=True, font_size="28sp", size_hint_y=None, height=dp(52)
            )
            self.messages = json.loads((Path(__file__).parent / "ui/messages.json").read_text())
            from jnius import autoclass

            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            lang = str(activity.getSharedPreferences("batchconv", 0).getString("lang", "ru"))
            self.dictionary = self.messages.get(lang, self.messages["ru"])
            self.status_label = Label(
                text=self.dictionary["common.checking"], font_size="14sp", halign="center"
            )
            self.status_label.bind(size=lambda label, size: setattr(label, "text_size", (size[0], None)))
            self.retry = Button(
                text=self.dictionary["common.retry"], size_hint_y=None, height=dp(50), disabled=True
            )
            self.retry.bind(on_release=lambda *_: self._start_local_services(0))
            self.stopped = False
            self.generation = 0
            self.paused = False
            self.starting = False
            self.root_box.add_widget(Label(size_hint_y=0.3))
            self.root_box.add_widget(self.title_label)
            self.root_box.add_widget(self.status_label)
            self.root_box.add_widget(self.retry)
            self.root_box.add_widget(Label(size_hint_y=0.3))
            self.manager = None
            self.http_server = None
            self.server_thread = None
            self.webview = None
            self.native_bridge = None
            self.notifications = None
            return self.root_box

        def on_start(self):
            Clock.schedule_once(self._start_local_services, 0.1)

        def _start_local_services(self, _dt):
            if self.starting or self.stopped:
                return
            self.generation += 1
            self.starting = True
            self.retry.disabled = True
            self.status_label.text = self.dictionary["common.checking"]
            threading.Thread(
                target=self._wait_ready, args=(self.generation, self.user_data_dir), daemon=True
            ).start()

        def _wait_ready(self, epoch, root):
            try:
                if self.http_server is None:
                    self._settings = Settings.for_android(root)
                    self._flask_app = create_app(self._settings)
                    self.manager = self._flask_app.extensions["batchconv_manager"]
                    self.http_server = make_server("127.0.0.1", 0, self._flask_app, threaded=True)
                    self.port = int(self.http_server.server_port)
                    self.base_url = f"http://127.0.0.1:{self.port}"
                    self._flask_app.config.update(
                        LOCAL_ORIGIN=self.base_url, LOCAL_HOST=f"127.0.0.1:{self.port}"
                    )
                    self.server_thread = threading.Thread(target=self.http_server.serve_forever, daemon=True)
                    self.server_thread.start()
                deadline = time.monotonic() + 12
                while epoch == self.generation and time.monotonic() < deadline:
                    conn = HTTPConnection("127.0.0.1", self.port, timeout=1)
                    try:
                        conn.request("GET", "/api/health")
                        response = conn.getresponse()
                        if (
                            response.status == 200
                            and json.loads(response.read(1024))["instance"]
                            == self._flask_app.config["INSTANCE_ID"]
                        ):
                            Runnable(self._open_webview)(epoch)
                            return
                    except (OSError, ValueError, KeyError):
                        time.sleep(0.1)
                    finally:
                        conn.close()
                    time.sleep(0.1)
                self._failed(epoch, "loopback_health_timeout")
            except Exception:
                self._failed(epoch, "startup_failed")

        def _failed(self, epoch, code):
            def display(_dt):
                if self.stopped or epoch != self.generation:
                    return
                self.starting = False
                self.status_label.text = self.dictionary["error_" + code] + "\n" + code
                self.retry.disabled = False
                Runnable(self._dispose)(epoch)

            Clock.schedule_once(display)

        def _dispose(self, epoch):
            if epoch != self.generation:
                return
            if self.native_bridge:
                self.native_bridge.close()
                self.native_bridge = None
            if self.webview:
                view, self.webview = self.webview, None
                view.removeJavascriptInterface("AndroidBridge")
                if view.getParent():
                    from jnius import cast

                    cast("android.view.ViewGroup", view.getParent()).removeView(view)
                view.destroy()

        def _watch(self, epoch, deadline):
            if epoch != self.generation or self.stopped or not self.native_bridge:
                return
            if self.client.hasFailed():
                self._failed(epoch, "webview_load_failed")
                return
            if self.native_bridge.isReady():
                self.starting = False
            elif time.monotonic() > deadline:
                self._failed(epoch, "ui_boot_timeout")
                return
            Clock.schedule_once(lambda _: self._watch(epoch, deadline), 0.5)

        def _open_webview(self, epoch):
            if self.stopped or epoch != self.generation:
                return
            base_url = self.base_url
            try:
                from jnius import autoclass

                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                WebView = autoclass("android.webkit.WebView")
                WebSettings = autoclass("android.webkit.WebSettings")
                WebViewClient = autoclass("org.batchconv.bridge.BatchConvWebViewClient")
                WebChromeBridge = autoclass("org.batchconv.bridge.BatchConvBridge")
                BuildVersion = autoclass("android.os.Build$VERSION")

            except Exception:
                self._failed(epoch, "bridge_class_missing")
                return
            try:
                activity = PythonActivity.mActivity
                if activity.isFinishing() or activity.isDestroyed():
                    raise RuntimeError("activity_gone")
                if self.notifications is None:
                    from batchconv.services.notifications import NotificationMonitor

                    notifier = autoclass("org.batchconv.bridge.JobNotifier")
                    self.notifications = NotificationMonitor(
                        self._flask_app.extensions["batchconv_service"],
                        notifier(activity.getApplicationContext()),
                    )
                    self.notifications.start()
                self.webview = WebView(activity)
                settings = self.webview.getSettings()
                settings.setJavaScriptEnabled(True)
                settings.setDomStorageEnabled(True)
                settings.setAllowFileAccess(False)
                settings.setAllowContentAccess(False)
                settings.setAllowFileAccessFromFileURLs(False)
                settings.setAllowUniversalAccessFromFileURLs(False)
                settings.setSupportZoom(True)
                settings.setBuiltInZoomControls(False)
                settings.setDisplayZoomControls(False)
                settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW)
                try:
                    if int(BuildVersion.SDK_INT) >= 26:
                        settings.setSafeBrowsingEnabled(True)
                except Exception:
                    pass

                self.native_bridge = WebChromeBridge(
                    activity, self.webview, base_url, self._get_token(), str(self._settings.import_dir)
                )
                self.webview.addJavascriptInterface(self.native_bridge, "AndroidBridge")
                self.webview.setWebChromeClient(self.native_bridge)
                self.client = WebViewClient(base_url)
                self.webview.setWebViewClient(self.client)
                params = autoclass("android.view.ViewGroup$LayoutParams")(-1, -1)
                activity.addContentView(self.webview, params)
                WebViewClient.installSystemBarInsets(self.webview)
                self.webview.loadUrl(base_url + "/")
                Clock.schedule_once(lambda _: self._watch(epoch, time.monotonic() + 20), 0.25)
            except Exception:
                self._failed(epoch, "webview_attach_failed")

        def _get_token(self) -> str:
            # Flask's application token is created once by create_app and is never logged.
            return self._flask_app.config["APP_TOKEN"]

        def on_pause(self):
            self.paused = True
            Runnable(self._lifecycle)()
            return True

        def _lifecycle(self):
            if not self.stopped and self.webview and not self.client.hasFailed():
                if self.paused:
                    self.webview.onPause()
                else:
                    if self.notifications:
                        self.notifications.sink.resumed()
                    self.webview.onResume()
                    self.webview.evaluateJavascript("window.batchConvResume?.()", None)

        def on_resume(self):
            self.paused = False
            Runnable(self._lifecycle)()

        def on_stop(self):
            self.stopped = True
            if self.notifications:
                self.notifications.close()
                self.notifications = None
            self.generation += 1
            Runnable(self._dispose)(self.generation)
            try:
                if self.http_server:
                    self.http_server.shutdown()
                    self.http_server.server_close()
            except Exception:
                pass
            try:
                if self.manager:
                    self.manager.close(timeout=5)
            except Exception:
                pass

    BatchConvAndroidApp().run()


if __name__ == "__main__":
    try:
        from kivy.utils import platform
    except Exception:
        platform = "unknown"
    if platform == "android":
        run_android()
    else:
        run_desktop()

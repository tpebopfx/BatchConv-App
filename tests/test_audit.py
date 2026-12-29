"""Regression checks for both publication gates, including an unavailable PyPI feed."""

import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from scripts.check_audit import clean, run_audit

PIN = "demo_lib==1.0"
DEP = {"name": "demo-lib", "version": "1.0", "vulns": []}


@pytest.mark.parametrize(
    "dependencies",
    [
        None,
        [None],
        [DEP, DEP],
        [dict(DEP, skip_reason="offline")],
        [dict(DEP, version="2.0")],
        [dict(DEP, vulns=None)],
        [dict(DEP, vulns=[{"id": "unsafe\nid"}])],
    ],
)
def test_reject_incomplete_report(dependencies):
    assert not clean({"dependencies": dependencies}, PIN)


def test_require_each_exact_pin_once():
    data = {"dependencies": [DEP]}
    assert clean(data, PIN)
    assert not clean(data, PIN + "\ndemo.lib==1.0")
    assert not clean(data, PIN + "\nother>=1")


@pytest.mark.parametrize("installed", (True, False))
def test_audit_reports_findings_on_scanner_failure(tmp_path, monkeypatch, capsys, installed):
    lock, report = tmp_path / "packages", tmp_path / "audit.json"
    lock.write_text(PIN)

    def scan(args, timeout):
        assert ("--disable-pip" in args) == ("--no-deps" in args) == installed
        assert ("--require-hashes" in args) != installed
        report.write_text(json.dumps({"dependencies": [dict(DEP, vulns=[{"id": "TEST-123"}])]}))
        return subprocess.CompletedProcess(args, 1)

    monkeypatch.setattr(subprocess, "run", scan)
    with pytest.raises(SystemExit, match="known vulnerabilities"):
        run_audit(lock, report, installed=installed)
    assert "demo-lib==1.0 TEST-123" in capsys.readouterr().err
    assert report.exists()


@pytest.mark.parametrize("failure", ["timeout", "missing", "malformed", "failed"])
def test_incomplete_audit_never_uses_a_stale_report(tmp_path, monkeypatch, failure):
    lock, report = tmp_path / "packages", tmp_path / "audit.json"
    lock.write_text(PIN)
    valid = json.dumps({"dependencies": [DEP]})
    report.write_text(valid)

    def scan(args, timeout):
        assert not report.exists()
        if failure == "timeout":
            raise subprocess.TimeoutExpired(args, timeout)
        if failure == "malformed":
            report.write_text("{")
        if failure == "failed":
            report.write_text(valid)
        return subprocess.CompletedProcess(args, int(failure == "failed"))

    monkeypatch.setattr(subprocess, "run", scan)
    with pytest.raises(SystemExit, match="Incomplete audit"):
        run_audit(lock, report)


def test_unavailable_audit_source(tmp_path, monkeypatch):
    """QA-008. Actual pip-audit, empty caches and a loopback-only rejecting proxy."""
    requests = []

    class Offline(BaseHTTPRequestHandler):
        def do_CONNECT(self):
            requests.append(self.path)
            self.send_error(503)

        def log_message(self, *args):
            pass

    lock = tmp_path / "packages"
    lock.write_text("flask==3.1.3\n")
    for key in ("HOME", "XDG_CACHE_HOME", "PIP_CACHE_DIR"):
        monkeypatch.setenv(key, str(tmp_path))
    with HTTPServer(("127.0.0.1", 0), Offline) as server:
        proxy = f"http://127.0.0.1:{server.server_port}"
        for key in ("no_proxy", "NO_PROXY"):
            monkeypatch.delenv(key, raising=False)
        for key in ("https_proxy", "HTTPS_PROXY"):
            monkeypatch.setenv(key, proxy)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with pytest.raises(SystemExit, match="Incomplete audit"):
                run_audit(lock, tmp_path / "audit.json", installed=True)
        finally:
            server.shutdown()
            thread.join()
    assert "pypi.org:443" in requests

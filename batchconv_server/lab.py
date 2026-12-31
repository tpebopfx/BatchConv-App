"""Ephemeral real HTTPS listener and single-purpose test client. Linux only."""

from __future__ import annotations

import http.client
import json
import os
import ssl
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from cheroot.server import HTTPConnection
from cheroot.ssl.builtin import BuiltinSSLAdapter
from cheroot.wsgi import Server

from .app import V1, create_app
from .worker import Scheduler

ADDRESS = "127.0.0.1"


class LabConnection(HTTPConnection):
    def close(self):
        # Cheroot 11.1.2 closes the reader and socket but leaves the writer to
        # GC. A disconnected peer may leave a buffered response to flush.
        try:
            self.wfile.close()
        except (ConnectionError, ssl.SSLEOFError, ssl.SSLZeroReturnError):
            # The peer has already gone. The receipt was committed before send.
            pass
        finally:
            super().close()


def certificates(folder):
    def run(*args):
        subprocess.run(
            ["openssl", *args],
            check=True,
            timeout=15,
            cwd=folder,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    run(
        "req",
        "-new",
        "-x509",
        "-newkey",
        "ec",
        "-pkeyopt",
        "ec_paramgen_curve:prime256v1",
        "-nodes",
        "-days",
        "1",
        "-subj",
        "/CN=BatchConv lab CA",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
        "-addext",
        "keyUsage=critical,keyCertSign,cRLSign",
        "-keyout",
        "ca.key",
        "-out",
        "ca.pem",
    )
    run(
        "req",
        "-new",
        "-newkey",
        "ec",
        "-pkeyopt",
        "ec_paramgen_curve:prime256v1",
        "-nodes",
        "-subj",
        "/CN=BatchConv lab",
        "-keyout",
        "server.key",
        "-out",
        "server.csr",
    )
    (folder / "extensions").write_text("subjectAltName=IP:127.0.0.1\nextendedKeyUsage=serverAuth\n")
    run(
        "x509",
        "-req",
        "-days",
        "1",
        "-in",
        "server.csr",
        "-CA",
        "ca.pem",
        "-CAkey",
        "ca.key",
        "-CAcreateserial",
        "-extfile",
        "extensions",
        "-out",
        "server.pem",
    )
    (folder / "ca.key").unlink()


class Client:
    def __init__(self, port, ca):
        self.port = port
        self.context = ssl.create_default_context(cafile=str(ca))

    def call(self, path, token=None, *, method="GET", body=None, key=None, extra=None):
        headers = {}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        if key is not None:
            headers["Idempotency-Key"] = key
        if isinstance(body, dict):
            body = json.dumps({"schema_version": 1, **body}).encode()
            headers["Content-Type"] = "application/json"
        elif isinstance(body, bytes):
            headers["Content-Type"] = "application/octet-stream"
        headers.update(extra or {})
        conn = http.client.HTTPSConnection(ADDRESS, self.port, context=self.context, timeout=6)
        try:
            conn.request(method, V1 + path, body=body, headers=headers)
            response = conn.getresponse()
            data = response.read(8193)
            if len(data) > 8192 or 300 <= response.status < 400:
                raise ValueError("invalid_response")
            if data and response.headers.get_content_type() == "application/json":
                data = json.loads(data)
            return response.status, data, response.headers
        finally:
            conn.close()


@contextmanager
def serve(store, *, bind=ADDRESS):
    if bind != ADDRESS or os.getenv("LISTEN_PID") or os.getenv("LISTEN_FDS"):
        raise ValueError("loopback_only")
    if not store.active.acquire(blocking=False):
        raise RuntimeError("scheduler_already_running")
    try:
        with _listen(store) as client:
            yield client
    finally:
        store.active.release()


@contextmanager
def _listen(store):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        certificates(folder)
        scheduler = Scheduler(store)
        httpd = Server(
            (ADDRESS, 0),
            create_app(store, scheduler),
            numthreads=3,
            max=3,
            accepted_queue_size=6,
            request_queue_size=6,
            timeout=4,
        )
        httpd.ConnectionClass = LabConnection
        httpd.max_request_header_size = 8192
        httpd.max_request_body_size = 4096
        httpd.ssl_adapter = BuiltinSSLAdapter(str(folder / "server.pem"), str(folder / "server.key"))
        httpd.ssl_adapter.context.minimum_version = ssl.TLSVersion.TLSv1_2
        httpd.prepare()
        host, port = httpd.socket.getsockname()
        if host != ADDRESS:
            httpd.stop()
            raise RuntimeError("unexpected_bind")
        listener = threading.Thread(target=httpd.serve, name="s3-https")
        listener.start()
        scheduler.thread.start()
        try:
            yield Client(port, folder / "ca.pem")
        finally:
            httpd.stop()
            listener.join()
            scheduler.close()

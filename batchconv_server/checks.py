"""Run explicitly with python -m unittest -v batchconv_server.checks on Linux."""

import concurrent.futures
import io
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from .lab import serve
from .storage import Store, sha
from .worker import PROFILE, REVISION, SAMPLE, SIZE, Scheduler


class Experiments(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.start()
        self.owner, self.a = self.store.provision()
        _, self.b = self.store.provision()

    def start(self):
        self.store = Store(self.root)
        self.addCleanup(self.store.close)

    def request(self, path, method="GET", *, expected=200, body=None, key=None, token=None, extra=None):
        status, data, headers = self.client.call(
            path, self.a if token is None else token, method=method, body=body, key=key, extra=extra
        )
        self.assertEqual(status, expected)
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))
        if status >= 400:
            self.assertEqual(set(data["error"]), {"code", "retryable", "request_id"})
            self.assertNotIn(self.a, str(data))
            self.assertNotIn(str(self.root), str(data))
        return data

    def upload(self):
        self.description = dict(
            display_name="sample.bmp", media_kind="image", size_bytes=len(SAMPLE), sha256=sha(SAMPLE)
        )
        args = dict(body=self.description, key="create", expected=201)
        doc = self.request("/uploads", "POST", **args)
        self.assertEqual(self.request("/uploads", "POST", **args), doc)
        return "/uploads/" + doc["upload_id"]

    def complete(self, path):
        self.request(path, "PATCH", expected=204, body=SAMPLE, extra={"Upload-Offset": "0"})
        first = self.request(path + "/complete", "POST", body={}, key="finish")
        self.assertEqual(first, self.request(path + "/complete", "POST", body={}, key="finish"))
        return first["asset_id"]

    def plan(self, asset, key="prepare"):
        self.options = dict(asset_id=asset, profile_id=PROFILE, capability_revision=REVISION)
        plan = self.request("/preparations", "POST", expected=201, key=key, body=self.options)
        return dict(
            preparation_id=plan["preparation_id"], plan_digest=plan["plan_digest"], client_request_id=key
        )

    def submit(self, body, expected=202, token=None):
        return self.request(
            "/jobs", "POST", key=body["client_request_id"], expected=expected, body=body, token=token
        )

    def finish(self, path):
        deadline = time.monotonic() + 18
        while time.monotonic() < deadline:
            result = self.request(path)
            if result["status"] in ("completed", "failed"):
                self.assertEqual(result["status"], "completed")
                self.assertEqual(result["revision"], 3)
                return self.request(path + "/artifacts")["artifacts"][0]
            time.sleep(0.03)
        self.fail("job timeout")

    def test_missing_response_after_acceptance(self):
        # Also observe interpreter shutdown. IOBase errors in the writer destructor
        # would otherwise exit with status zero after a successful replay.
        result = subprocess.run(
            [sys.executable, "-m", "batchconv_server.lost_response"],
            capture_output=True,
            text=True,
            timeout=35,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS TR-007", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_private_config(self):
        with self.assertRaises(BlockingIOError):
            Store(self.root)
        with self.assertRaises(ValueError), serve(self.store, bind="example.invalid"):
            self.fail()
        with patch.dict(os.environ, {"LISTEN_PID": "1"}), self.assertRaises(ValueError), serve(self.store):
            self.fail()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            folder.chmod(0o755)
            with self.assertRaises(ValueError):
                Store(folder)
            folder.chmod(0o700)
            (folder / "lab.sqlite3").symlink_to(self.store.path)
            with self.assertRaises(ValueError):
                Store(folder)
            (folder / "lab.sqlite3").unlink()
            with closing(Store(folder)) as other:
                self.assertNotEqual(other.server_id, self.store.server_id)

    def test_verified_tls_and_scopes(self):
        with serve(self.store) as client:
            self.client = client
            with self.assertRaises(RuntimeError), serve(self.store):
                self.fail()
            code, hello, _ = client.call("/hello")
            self.assertEqual(code, 200)
            self.assertEqual(set(hello), {"server_id", "instance_id", "schema_version", "major", "minor"})
            self.assertEqual(hello["server_id"], self.store.server_id)
            for context, hostname in [
                (ssl.create_default_context(), "127.0.0.1"),
                (client.context, "wrong.invalid"),
            ]:
                with socket.create_connection(("127.0.0.1", client.port), timeout=4) as sock:
                    with self.assertRaises(ssl.SSLCertVerificationError):
                        context.wrap_socket(sock, server_hostname=hostname)
            for path in ("/capabilities", "/jobs/x", "/requests/x", "/artifacts/x"):
                self.assertEqual(client.call(path)[0], 401)
            self.assertEqual(client.call("/capabilities", extra={"X-App-Token": self.a})[0], 401)
            for path in ("/dev-config", "/static/app.js", "/"):
                self.assertEqual(client.call(path)[0], 404)
            self.request("/capabilities", extra={"Origin": "https://example.invalid"}, expected=400)
            self.request("/capabilities?x=1", expected=400)
            self.request("/capabilities", token="x" * 43, expected=401)
            self.request("/capabilities", token=self.store.provision(ttl=-1)[1], expected=401)
            viewer = self.store.provision(writer=False)[1]
            cap = self.request("/capabilities", token=viewer)
            self.assertEqual(cap["profiles"], [PROFILE])
            self.assertTrue(cap["synthetic_only"])
            self.request("/uploads", "POST", body={}, token=viewer, expected=403)
            self.store.revoke(self.owner)
            self.request("/capabilities", expected=401)
            self.assertNotIn(self.a.encode(), self.store.path.read_bytes())
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", client.port), timeout=2).close()

    def test_bad_inputs_and_checked_transfer(self):
        with serve(self.store) as self.client:
            path = self.upload()
            for bad in [
                dict(schema_version=True),
                dict(schema_version=2),
                dict(path="ignored"),
                dict(size_bytes=True),
                dict(display_name="../sample.bmp"),
                dict(sha256="0" * 64),
            ]:
                self.request("/uploads", "POST", body={**self.description, **bad}, key="bad", expected=400)
            self.request(
                "/uploads",
                "POST",
                body=b'{"schema_version":1,"schema_version":1}',
                key="bad",
                expected=400,
                extra={"Content-Type": "application/json"},
            )
            self.request("/uploads", "POST", body=b"abc", expected=415)
            self.request("/uploads", "POST", body={}, extra={"Content-Encoding": "gzip"}, expected=400)
            self.request(path + "/complete", "POST", body={}, key="finish", expected=409)
            for content, offset, status in [
                (SAMPLE, "1", 409),
                (SAMPLE[:-1], "0", 400),
                (bytes(len(SAMPLE)), "0", 400),
            ]:
                self.request(path, "PATCH", expected=status, body=content, extra={"Upload-Offset": offset})
            asset = self.complete(path)
            self.request(path, "PATCH", expected=409, body=SAMPLE, extra={"Upload-Offset": "0"})
            body = self.plan(asset)
            self.request(
                "/preparations",
                "POST",
                expected=409,
                key="unknown",
                body={**self.options, "capability_revision": "old"},
            )
            self.submit({**body, "plan_digest": "wrong"}, expected=409)
            self.assertEqual(self.submit(body)["status"], "queued")

    def test_concurrent_receipt_foreign_objects_and_output_integrity(self):
        with serve(self.store) as self.client:
            path = self.upload()
            self.request(path, "PATCH", body=SAMPLE, expected=404, token=self.b, extra={"Upload-Offset": "0"})
            self.request(path + "/complete", "POST", body={}, key="finish", expected=404, token=self.b)
            asset = self.complete(path)
            body = self.plan(asset)
            self.request(
                "/preparations", "POST", expected=404, token=self.b, key="prepare", body=self.options
            )
            self.submit(body, expected=404, token=self.b)
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                replies = list(pool.map(self.submit, [body] * 3))
            self.assertEqual(replies, [replies[0]] * 3)
            self.submit({**body, "plan_digest": "changed"}, expected=409)
            self.submit({**body, "client_request_id": "again"}, expected=409)
            self.assertEqual(self.request("/requests/prepare"), replies[0])
            path = "/jobs/" + replies[0]["job_id"]
            artifact = self.finish(path)
            link = "/artifacts/" + artifact["artifact_id"]
            for resource in ("/requests/prepare", path, path + "/artifacts", link):
                self.assertEqual(
                    self.request(resource, expected=404, token=self.b)["error"]["code"], "not_found"
                )
            self.assertEqual(self.client.call(link, self.b, method="HEAD")[0], 404)
            self.request(link, expected=416, extra={"Range": "bytes=0-4"})
            data = self.request(link)
            self.assertEqual(sha(data), artifact["sha256"])
            self.assertEqual(len(data), artifact["size_bytes"])
            with Image.open(io.BytesIO(data)) as png, Image.open(io.BytesIO(SAMPLE)) as bmp:
                self.assertEqual((png.format, png.size), ("PNG", SIZE))
                self.assertEqual(png.tobytes(), bmp.tobytes())
            with self.store.transaction() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone()[0], 1)
                db.execute("UPDATE jobs SET data=zeroblob(length(data))")
            self.request(link, expected=409)
            self.request(path + "/artifacts", expected=409)

    def test_restart_after_claim_and_lost_acceptance(self):
        # Hold the consumer at a deterministic boundary, without replacing the database or API.
        before = self.store.server_id, self.store.instance_id
        with (
            patch.object(Scheduler, "run", lambda self: self.stop.wait(25)),
            serve(self.store) as self.client,
        ):
            asset = self.complete(self.upload())
            bodies = [self.plan(asset, "id" + str(i)) for i in range(5)]
            replies = [self.submit(body) for body in bodies[:4]]
            self.submit(bodies[4], expected=429)
            self.assertEqual(self.submit(bodies[0]), replies[0])
        self.store.close()
        child = subprocess.run(
            [sys.executable, "-m", "batchconv_server.checks", "claim", str(self.root)], timeout=12
        )
        self.assertEqual(child.returncode, 37)
        self.start()
        self.assertEqual(before[0], self.store.server_id)
        self.assertNotEqual(before[1], self.store.instance_id)
        with serve(self.store) as self.client:
            for body, reply in zip(bodies, replies, strict=False):
                self.assertEqual(self.submit(body), reply)
                self.assertEqual(self.request("/requests/" + body["client_request_id"]), reply)
            failed = self.request("/jobs/" + replies[0]["job_id"])
            self.assertEqual((failed["status"], failed["error_code"]), ("failed", "worker_interrupted"))
            self.request("/jobs/" + replies[0]["job_id"] + "/artifacts", expected=409)
            for reply in replies[1:]:
                self.finish("/jobs/" + reply["job_id"])
            self.finish("/jobs/" + self.submit(bodies[4])["job_id"])
            with self.store.transaction() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone()[0], 5)
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__" and sys.argv[1:2] == ["claim"]:
    store = Store(Path(sys.argv[2]))
    if store.claim() is not None:
        os._exit(37)
    raise RuntimeError("nothing_to_claim")

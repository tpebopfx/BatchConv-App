"""Synthetic HTTPS experiment for TR-007. Run as a module from the repository root."""

import http.client
import json
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from batchconv_server.lab import serve
from batchconv_server.storage import Store, sha
from batchconv_server.worker import PROFILE, REVISION, SAMPLE


def run(root):
    with closing(Store(root)) as store, serve(store) as client:
        identity = store.server_id
        _, token = store.provision()
        _, stranger = store.provision()
        description = dict(
            display_name="sample.bmp", media_kind="image", size_bytes=len(SAMPLE), sha256=sha(SAMPLE)
        )
        status, created, _ = client.call("/uploads", token, method="POST", body=description, key="create")
        assert status == 201
        path = "/uploads/" + created["upload_id"]
        assert client.call(path, token, method="PATCH", body=SAMPLE, extra={"Upload-Offset": "0"})[0] == 204
        status, asset, _ = client.call(path + "/complete", token, method="POST", body={}, key="complete")
        assert status == 200
        options = dict(asset_id=asset["asset_id"], profile_id=PROFILE, capability_revision=REVISION)
        status, plan, _ = client.call("/preparations", token, method="POST", body=options, key="prepare")
        assert status == 201
        body = dict(
            schema_version=1,
            preparation_id=plan["preparation_id"],
            plan_digest=plan["plan_digest"],
            client_request_id="lost",
        )
        # Send a complete request but never read the response.
        with closing(
            http.client.HTTPSConnection("127.0.0.1", client.port, context=client.context, timeout=5)
        ) as conn:
            conn.request(
                "POST",
                "/api/v1/jobs",
                json.dumps(body).encode(),
                {
                    "Authorization": "Bearer " + token,
                    "Idempotency-Key": "lost",
                    "Content-Type": "application/json",
                },
            )
        for _ in range(60):
            status, receipt, _ = client.call("/requests/lost", token)
            if status == 200:
                break
            time.sleep(0.05)
        assert status == 200
    with closing(Store(root)) as store, serve(store) as client:
        assert store.server_id == identity

        def retry(_):
            status, reply, _ = client.call("/jobs", token, method="POST", body=body, key="lost")
            assert status == 202 and reply == receipt
            return reply["job_id"]

        with ThreadPoolExecutor(3) as pool:
            ids = set(pool.map(retry, range(3)))
        assert ids == {receipt["job_id"]}
        assert (
            client.call("/jobs", token, method="POST", body=dict(body, plan_digest="changed"), key="lost")[0]
            == 409
        )
        for path in ("/requests/lost", "/requests/unknown", "/jobs/" + receipt["job_id"], "/jobs/j_unknown"):
            status, error, _ = client.call(path, stranger)
            assert status == 404 and error["error"]["code"] == "not_found"
        with store.transaction() as db:
            assert db.execute("SELECT count(*) FROM jobs").fetchone()[0] == 1
            assert db.execute("SELECT count(*) FROM receipts WHERE kind='job'").fetchone()[0] == 1
    print(
        "PASS TR-007: discarded response, server restart, three concurrent retries, one job and one receipt"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))

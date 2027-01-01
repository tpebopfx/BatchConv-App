"""Race duplicate submissions and cleanup using synthetic private imports on Linux."""

import json
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from threading import Barrier
from zipfile import ZipFile

from PIL import Image

from batchconv.api import create_app
from batchconv.formats import FormatRegistry
from batchconv.settings import Settings

ROUNDS, CLIENTS, COPIES = 4, 8, 4
ENDPOINT = "/api/jobs/import"


def run(settings):
    app = create_app(settings, registry=FormatRegistry(ffmpeg_path=str(settings.data_dir / "no-media")))
    manager = app.extensions["batchconv_manager"]
    headers = {"X-App-Token": app.config["APP_TOKEN"]}
    client = app.test_client()
    width = settings.max_batch_files
    totals = {"submitted": 0, "jobs": 0, "removed": 0, "downloaded": 0, "not_found": 0, "archives": 0}

    def submit(body):
        reply = app.test_client().post(ENDPOINT, json=body, headers=headers)
        assert reply.status_code == 202, reply.json
        return reply.json["job_id"]

    def race(index, barrier, jobs, hashes):
        own = app.test_client()
        barrier.wait(timeout=30)
        if index == CLIENTS // 2:
            reply = own.delete("/api/history/terminal", headers=headers)
            assert reply.status_code == 200 and reply.json["deleted"] == len(jobs)
            return "removed", len(jobs)
        with own.get(f"/api/jobs/{jobs[index]}/result", headers=headers) as response:
            if response.status_code == 404:
                assert response.json == {"error": "job_not_found"}
                return "not_found", 1
            assert response.status_code == 200
            assert sha256(response.data).digest() == hashes[index]
            return "downloaded", 1

    try:
        with ThreadPoolExecutor(CLIENTS) as pool:
            for batch in range(ROUNDS):
                bodies = []
                for index in range(width):
                    key = f"{batch * width + index:032x}"
                    path = settings.import_dir / key / "source.bin"
                    path.parent.mkdir()
                    Image.new("RGB", (21 + index, 31), (index, batch, 123)).save(path, "PNG")
                    bodies.append(
                        dict(
                            import_id=key,
                            client_request_id=key,
                            original_name="номер.png",
                            profile_id="image_to_png",
                        )
                    )
                attempts = [body for body in bodies for _ in range(COPIES)]
                replies = list(pool.map(submit, attempts, timeout=90))
                jobs = replies[::COPIES]
                assert len(set(jobs)) == width and replies == [job for job in jobs for _ in range(COPIES)]
                totals["submitted"] += len(replies)
                totals["jobs"] += len(jobs)
                until = time.monotonic() + 60
                while manager._queue.unfinished_tasks and time.monotonic() < until:
                    time.sleep(0.01)
                assert manager._queue.unfinished_tasks == 0
                assert not list(settings.work_dir.iterdir()) and not list(settings.import_dir.iterdir())
                items = client.get("/api/history", headers=headers).json["items"]
                assert {item["job_id"] for item in items if item["result_available"]} == set(jobs)
                assert len(items) == width
                result = client.post("/api/archives", headers=headers, json={"job_ids": jobs})
                assert result.status_code == 201, result.json
                url = f"/api/archives/{result.json['archive_id']}/result"
                with client.get(url, headers=headers) as response, ZipFile(BytesIO(response.data)) as archive:
                    assert archive.testzip() is None and len(set(archive.namelist())) == width
                    hashes = []
                    for index, name in enumerate(archive.namelist()):
                        data = archive.read(name)
                        hashes.append(sha256(data).digest())
                        with Image.open(BytesIO(data)) as img:
                            assert img.size == (21 + index, 31) and img.getpixel((0, 0)) == (
                                index,
                                batch,
                                123,
                            )
                totals["archives"] += 1
                barrier = Barrier(CLIENTS)
                tasks = [pool.submit(race, i, barrier, jobs, hashes) for i in range(CLIENTS)]
                for task in tasks:
                    outcome, count = task.result(timeout=60)
                    totals[outcome] += count
                for body in bodies:
                    reply = client.post(ENDPOINT, headers=headers, json=body)
                    assert reply.status_code == 410 and reply.json == {"error": "job_removed"}
                assert not manager.database.list_jobs() and not list(settings.result_dir.iterdir())
                with manager.database.connection() as db:
                    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        manager.close()
    return totals


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(run(Settings(Path(folder)))))

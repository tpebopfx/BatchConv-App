"""Open the same synthetic history from two source trees in isolated Python processes.

Run from the new project root with the unpacked baseline directory as sole argument.
"""

import io
import json
import subprocess
import sys
import tempfile
import time
from hashlib import sha256
from pathlib import Path


def run(root: Path, data: Path, step: int):
    sys.path.insert(0, str(root))
    from PIL import Image

    import batchconv
    from batchconv.api import create_app
    from batchconv.formats import FormatRegistry
    from batchconv.settings import Settings

    assert Path(batchconv.__file__).resolve().parent == root / "batchconv"
    settings = Settings(data)
    app = create_app(settings, registry=FormatRegistry(ffmpeg_path=str(data / "absent")))
    client = app.test_client()
    client.environ_base["HTTP_X_APP_TOKEN"] = app.config["APP_TOKEN"]
    manager = app.extensions["batchconv_manager"]
    book = data.parent / "receipts.json"
    receipts = json.loads(book.read_text()) if book.exists() else {}
    try:
        if step < 2:
            buf = io.BytesIO()
            Image.new("RGB", (17 + step, 19), ("orange", "green")[step]).save(buf, "PNG")
            name = f"проверка №{step + 1} 🦊.png"
            result = client.post(
                "/api/jobs", data={"file": (io.BytesIO(buf.getvalue()), name), "profile_id": "image_to_png"}
            )
            assert result.status_code == 202, result.json
            key = result.json["job_id"]
            until = time.monotonic() + 15
            while time.monotonic() < until:
                if manager.status(key)["status"] in manager.TERMINAL:
                    break
                time.sleep(0.02)
            assert manager.status(key)["status"] == "completed"
            path, _ = manager.get_output(key)
            receipts[key] = [name, sha256(path.read_bytes()).hexdigest()]
            book.write_text(json.dumps(receipts))
        items = client.get("/api/history").json["items"]
        assert len(items) == len(receipts) == min(step + 1, 2)
        assert {item["job_id"] for item in items} == set(receipts)
        for item in items:
            key = item["job_id"]
            name, digest = receipts[key]
            assert item["original_name"] == name and item["result_available"]
            assert not {"job_metadata", "output_relpath", "source_path"}.intersection(item)
            with client.get(f"/api/jobs/{key}/result") as download:
                assert download.status_code == 200 and sha256(download.data).hexdigest() == digest
            row = manager.database.get_job(key)
            assert row["output_relpath"] == f"results/{key}.png"
            assert row["job_metadata"]["output_sha256"] == digest
        with manager.database.connection() as conn:
            assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        if step == 2:
            res = client.delete("/api/history/terminal")
            assert res.status_code == 200 and res.json["deleted"] == 2
            assert not list(settings.result_dir.iterdir()) and not manager.database.restore_jobs()
    finally:
        manager.close()


def compare(first: Path, second: Path):
    for tree in (first, second):
        assert (tree / "batchconv" / "__init__.py").is_file()
    for initial, alternate in ((first, second), (second, first)):
        with tempfile.TemporaryDirectory() as folder:
            for step, tree in enumerate((initial, alternate, initial)):
                command = [
                    sys.executable,
                    "-I",
                    str(Path(__file__).resolve()),
                    "--child",
                    str(tree),
                    str(Path(folder) / "data"),
                    str(step),
                ]
                subprocess.run(command, check=True, timeout=45)
    print("PASS both directions: 6 isolated starts, SQLite v2, Unicode, SHA-256, API, cleanup")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    if len(sys.argv) == 2:
        compare(Path(sys.argv[1]).resolve(), Path.cwd().resolve())
    elif len(sys.argv) == 5 and sys.argv[1] == "--child":
        run(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
    else:
        raise SystemExit("Usage: python docs/evidence/s214/history_compat.py BASE_DIR")

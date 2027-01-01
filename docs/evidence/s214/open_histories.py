"""Exercise the real WAL switch and migrations with independent connections."""

import json
import sqlite3
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from batchconv.database import HistoryDatabase


def open_one(path, barrier):
    barrier.wait(timeout=10)
    try:
        HistoryDatabase(path)
    except sqlite3.Error as exc:
        return str(exc)


def run(files=100, workers=4):
    errors = Counter()
    with tempfile.TemporaryDirectory() as root, ThreadPoolExecutor(max_workers=workers) as pool:
        for index in range(files):
            barrier = threading.Barrier(workers)
            path = Path(root) / f"{index}.sqlite3"
            tasks = [pool.submit(open_one, path, barrier) for _ in range(workers)]
            for task in tasks:
                error = task.result(timeout=45)
                if error:
                    errors[error] += 1
            # A fresh HistoryDatabase here could fix a failed initialization.
            conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
            try:
                assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
                assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
                assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            finally:
                conn.close()
    print(json.dumps({"attempts": files * workers, "files": files, "errors": errors}))
    assert not errors


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    run()

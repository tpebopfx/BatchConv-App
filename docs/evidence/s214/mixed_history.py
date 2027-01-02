"""Exercise real pagination and result access after reopening a mixed SQLite history."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.test_stabilization import job, session


def check(root: Path) -> None:
    count = 117
    expected = {}
    with session(root) as (client, manager, _):
        db = manager.database
        source = job(client, manager, "reference")
        reference = db.get_job(source)
        original = manager.get_output(source)[0].read_bytes()
        expected[source] = (True, reference["result_metadata"], reference["original_name"])
        for n in range(1, count):
            key = f"{n:032x}"
            name = f"Тест 🦊 {n}.png"
            rel = f"results/{key}.png"
            dest = root / rel
            dest.write_bytes(original)
            report = {"язык": "русский", "имя": name}
            db.upsert_job(
                dict(reference, job_id=key, original_name=name, output_relpath=rel, result_metadata=report)
            )
            kind = n % 6
            damaged = (None, '{"err":1,"err":2}', b"\xff", '{"score":1e4096}', '{"err":"\\ud800"}', b"\x80")[
                kind
            ]
            if kind:
                with db.connection() as conn:
                    if kind == 5:
                        conn.execute(
                            "UPDATE jobs SET job_metadata_json=CAST(? AS TEXT) WHERE job_id=?", (damaged, key)
                        )
                        dest.write_bytes(b"x" * len(original))
                    else:
                        conn.execute("UPDATE jobs SET result_metadata_json=? WHERE job_id=?", (damaged, key))
                        report = {}
            expected[key] = (kind != 5, report, name)
    order = sorted(expected, reverse=True)
    for limit in (1, 13, 50, 100):
        with session(root) as (client, manager, _):
            seen = []
            query = {"limit": limit}
            while True:
                response = client.get("/api/history", query_string=query)
                assert response.status_code == 200
                data = json.loads(response.data)
                for row in data["items"]:
                    key = row["job_id"]
                    assert key == order[len(seen)]
                    seen.append(key)
                    available, report, name = expected[key]
                    assert row["result_available"] is available
                    assert row["original_name"] == name and row["result_metadata"] == report
                    if limit == 50:
                        result = client.get(f"/api/jobs/{key}/result")
                        assert result.status_code == (200 if available else 409)
                        if available:
                            assert result.data == original
                        result.close()
                if not data["next_cursor"]:
                    break
                assert data["items"] and len(seen) <= count
                query["before"] = data["next_cursor"]
            assert seen == order
            with manager.database.connection() as conn:
                assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    print(
        "PASS",
        count,
        "rows, 4 restarts, limits 1/13/50/100,",
        sum(not item[0] for item in expected.values()),
        "unavailable results",
    )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        check(Path(directory))

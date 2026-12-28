from batchconv.database import HistoryDatabase


def test_database_upsert_and_history_are_persistent(tmp_path):
    db_path = tmp_path / "history.sqlite3"
    db = HistoryDatabase(db_path)
    row = {
        "job_id": "a" * 32,
        "original_name": "photo.png",
        "output_name": "photo.jpg",
        "profile_id": "image_to_jpeg",
        "status": "completed",
        "progress": 100,
        "stage": "completed",
        "created_at": "2026-12-23T12:00:00+00:00",
        "updated_at": "2026-12-23T12:00:01+00:00",
        "elapsed_seconds": 1,
        "eta_seconds": 0,
        "output_relpath": "results/one.jpg",
        "output_bytes": 123,
        "error_code": None,
        "error_message": None,
    }
    db.upsert_job(row)
    assert db.get_job(row["job_id"])["output_name"] == "photo.jpg"
    assert len(db.list_jobs(limit=10)) == 1

    db_again = HistoryDatabase(db_path)
    assert db_again.get_job(row["job_id"])["status"] == "completed"


def test_history_cursor_is_stable_when_timestamps_are_equal(tmp_path):
    db = HistoryDatabase(tmp_path / "history.sqlite3")
    created_at = "2026-12-23T12:00:00+00:00"
    for suffix in ("a", "b", "c"):
        db.upsert_job(
            {
                "job_id": suffix * 32,
                "original_name": f"{suffix}.png",
                "output_name": f"{suffix}.jpg",
                "profile_id": "image_to_jpeg",
                "status": "completed",
                "progress": 100,
                "stage": "completed",
                "created_at": created_at,
                "updated_at": created_at,
                "elapsed_seconds": 1,
                "eta_seconds": 0,
                "output_relpath": f"results/{suffix}.jpg",
                "output_bytes": 10,
                "error_code": None,
                "error_message": None,
            }
        )
    first_page = db.list_jobs(limit=2)
    assert [item["job_id"][0] for item in first_page] == ["c", "b"]
    next_page = db.list_jobs(limit=2, before=(first_page[-1]["created_at"], first_page[-1]["job_id"]))
    assert [item["job_id"][0] for item in next_page] == ["a"]

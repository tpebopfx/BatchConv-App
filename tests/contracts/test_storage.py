"""Test private storage independently of the worker and web application."""

import subprocess
import sys
from hashlib import sha256
from threading import Event
from zipfile import ZipFile

import pytest

from batchconv.settings import Settings
from batchconv.storage.archives import create_archive
from batchconv.storage.files import file_identity
from batchconv.storage.results import ResultStore, result_digest


def test_storage_can_be_imported_independently():
    subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            """
import sys
from batchconv.storage.imports import Imports
from batchconv.storage.results import ResultStore
assert "sqlite3" not in sys.modules
from batchconv.storage.archives import create_archive
# Archive errors use sqlite3.SQLITE_FULL but never initialize the repository.
assert "batchconv.storage.database" not in sys.modules
assert "batchconv.storage.schema" not in sys.modules
from batchconv.storage.database import HistoryDatabase
for name in ("batchconv.jobs", "batchconv.api", "batchconv.tools", "batchconv.compute",
             "batchconv.database", "batchconv.imports", "batchconv.services", "flask", "PIL"):
    assert name not in sys.modules, name
""",
        ],
        check=True,
        timeout=8,
    )


@pytest.fixture
def output(tmp_path):
    settings = Settings(tmp_path)
    settings.prepare()
    key = "c" * 32
    path = settings.result_dir / (key + ".png")
    data = b"result"
    path.write_bytes(data)
    job = {
        "job_id": key,
        "output_relpath": "results/" + path.name,
        "output_bytes": len(data),
        "job_metadata": {"output_sha256": sha256(data).hexdigest()},
    }
    return ResultStore(settings), path, job


def test_result_digest_stops_on_cancellation_or_changed_identity(output):
    store, path, job = output
    identity = file_identity(path)
    cancel = Event()
    cancel.set()
    with pytest.raises(InterruptedError, match="cancelled"):
        result_digest(path, identity, cancel)
    assert store.valid(job)
    replaced = path.with_suffix(".tmp")
    replaced.write_bytes(b"broken")
    replaced.replace(path)
    with pytest.raises(RuntimeError, match="result_verification_failed"):
        result_digest(path, identity)
    assert not store.valid(job)


def test_staging_never_follows_links_or_conflicting_names(output, tmp_path):
    store, path, job = output
    original = path.rename(tmp_path / "original")
    path.symlink_to(original)
    assert not store.valid(job)
    with pytest.raises(OSError, match="result_cleanup_conflict"):
        store.stage_deletion(job)
    path.unlink()
    pending = path.with_name(path.name + ".deleting")
    pending.symlink_to(original)
    store.recover({})
    assert pending.is_symlink()
    pending.unlink()
    original.replace(path)
    store.stage_deletion(job)
    path.write_bytes(b"newer")
    store.recover({job["job_id"]: job})
    assert path.read_bytes() == b"newer" and pending.read_bytes() == b"result"
    with pytest.raises(OSError, match="result_cleanup_conflict"):
        store.stage_deletion(job)
    path.unlink()
    store.recover({job["job_id"]: job})
    assert store.valid(job) and not pending.exists()


def test_archive_preserves_order_and_handles_duplicate_names_and_ids(output):
    store, first, job = output
    second = first.with_name("d" * 32 + ".png")
    second.write_bytes(b"second")
    files = {job["job_id"]: first, second.stem: second}

    def resolve(key):
        return files[key], {"output_name": "../Фото.png"}

    archive_id, archive_path = create_archive(store.settings, [second.stem, first.stem, second.stem], resolve)
    assert archive_id
    with ZipFile(archive_path) as archive:
        assert archive.testzip() is None
        assert archive.namelist() == ["Фото.png", "Фото_1.png"]
        assert archive.read("Фото.png") == b"second"
        assert archive.read("Фото_1.png") == b"result"


def test_legacy_imports_share_the_same_implementations():
    from batchconv import database, imports, requests
    from batchconv.api.requests import Attempts, control_payload
    from batchconv.storage.database import HistoryDatabase
    from batchconv.storage.imports import Entry, Imports

    assert database.HistoryDatabase is HistoryDatabase
    assert imports.Entry is Entry and imports.Imports is Imports
    assert requests.Attempts is Attempts and requests.control_payload is control_payload


def test_nested_request_leases_and_worker_release_only_their_own_hold(tmp_path):
    from batchconv.core.errors import ContractError
    from batchconv.storage.imports import Imports

    registry = Imports(tmp_path)
    key, name = "a" * 32, "август.png"
    source = registry.path(key)
    source.parent.mkdir()
    source.write_bytes(b"photo")
    registry.acquire(key, "worker", name)
    with registry.lease(key, name) as first:
        with pytest.raises(ContractError, match="source_unavailable"):
            with registry.lease(key, "other.png"):
                pytest.fail("changed name accepted")
        failure = ValueError("consumer failed")
        with pytest.raises(ValueError) as caught:
            with registry.lease(key, name) as second:
                assert second == first == source
                assert len(registry.entries[key].holders) == 3
                assert registry.request_delete(key) == "pending_delete"
                raise failure
        assert caught.value is failure
        assert first.read_bytes() == b"photo" and len(registry.entries[key].holders) == 2
        with pytest.raises(ContractError, match="source_unavailable"):
            with registry.lease(key, name):
                pytest.fail("pending import reused")
    assert registry.entries[key].holders == {"worker"}
    assert source.read_bytes() == b"photo"
    registry.release(key, "worker")
    assert key not in registry.entries and not source.parent.exists()
    with pytest.raises(ContractError, match="import_not_found"):
        with registry.lease(key, name):
            pytest.fail("missing file accepted")

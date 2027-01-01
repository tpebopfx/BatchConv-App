"""Check requests racing process startup and signals racing process exit."""

from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from batchconv import jobs
from batchconv.jobs import control, manager
from batchconv.storage import files


@pytest.fixture
def active(monkeypatch):
    monkeypatch.setattr(control, "os", SimpleNamespace(name="posix"))
    monkeypatch.setattr(control, "signal", SimpleNamespace(SIGCONT="cont", SIGSTOP="stop"))
    process = Mock()
    process.poll.return_value = None
    return dict(
        status="processing",
        stage="encoding_pass1",
        process=process,
        cancel_event=Event(),
        pause_event=Event(),
    )


def test_existing_jobs_imports():
    assert jobs.JobManager is manager.JobManager
    assert jobs.ManagerClosed is manager.ManagerClosed
    assert jobs.path_is_inside is files.path_is_inside
    assert jobs.safe_display_name is files.safe_display_name
    assert jobs.file_identity is files.file_identity


def test_process_exits_before_pause_or_resume(active):
    process = active["process"]
    process.send_signal.side_effect = ProcessLookupError
    assert control.pause(active) == (False, "process_not_running")
    assert not active["pause_event"].is_set() and active["status"] == "processing"
    process.send_signal.side_effect = None
    assert control.pause(active) == (True, "ok")
    process.send_signal.side_effect = ProcessLookupError
    assert control.resume(active) == (False, "process_not_running")
    assert active["pause_event"].is_set() and active["status"] == "paused"


def test_cancel_takes_priority_over_pause_on_attach(active):
    active["cancel_event"].set()
    active["pause_event"].set()
    process = active.pop("process")
    control.attach(active, process)
    assert active["process"] is process
    process.terminate.assert_called_once_with()
    process.send_signal.assert_not_called()


def test_retry_after_pause_restores_stage_and_accounts_for_time(active, monkeypatch):
    times = iter([11.0, 14.5])
    monkeypatch.setattr(control, "time", SimpleNamespace(monotonic=lambda: next(times)))
    assert control.pause(active) == (True, "ok")
    assert not control.can_pause(active) and control.can_resume(active)
    assert control.resume(active) == (True, "ok")
    assert active["total_paused_seconds"] == 3.5
    assert active["stage"] == "encoding_pass1"
    active["stage"] = "verifying"
    assert not control.can_pause(active)
    assert control.pause(active) == (False, "invalid_transition")


def test_close_resumes_paused_process_before_termination(active):
    process = active["process"]
    control.terminate(process, paused=True)
    assert process.method_calls == [call.send_signal("cont"), call.terminate()]

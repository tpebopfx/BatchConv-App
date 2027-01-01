import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from batchconv.services.notifications import NotificationMonitor, presentation


def row(key, module="converter", **changes):
    fields = {
        "ref": SimpleNamespace(job_id=key),
        "module_id": module,
        "status": "processing",
        "progress": 0.378,
        "can_pause": True,
        "can_resume": False,
        "can_cancel": True,
        "original_name": "private",
        "error_message": "private",
    }
    return SimpleNamespace(**{**fields, **changes})


@pytest.mark.parametrize(
    "value, expected", [(None, -1), (0, 0), (0.378, 38), (0.995, 99), (0.99999, 99), (1.0, 100)]
)
def test_notification_only_contains_public_state(value, expected):
    assert presentation(row("a", progress=value)) == (
        "a",
        "converter",
        "processing",
        expected,
        True,
        False,
        True,
    )


def test_batch_cancel_excludes_other_tools_and_already_cancelling():
    service, bridge = Mock(), Mock()
    service.manager.active_snapshots.side_effect = [
        [row("a"), row("b", can_cancel=False), row("c", "encoder"), row("d")],
        [row("c", "encoder")],
    ]
    bridge.takeAction.return_value = "cancel"
    assert NotificationMonitor(service, bridge).refresh()
    bridge.cancelSeries.assert_called_once_with("a")
    assert [c.args for c in service.control.call_args_list] == [("d", "cancel"), ("a", "cancel")]
    assert bridge.present.call_args.args == presentation(row("c", "encoder"))


@pytest.mark.parametrize("action", ["pause", "resume", "cancel", "unknown"])
def test_disabled_controls_do_not_reach_the_queue(action):
    service, bridge = Mock(), Mock()
    service.manager.active_snapshots.return_value = [row("a", can_pause=False, can_cancel=False)]
    bridge.takeAction.return_value = action
    assert NotificationMonitor(service, bridge).refresh()
    service.control.assert_not_called()
    bridge.cancelSeries.assert_not_called()


def test_monitor_idle_wake_failure_recovery_and_shutdown():
    service, bridge = Mock(), Mock()
    event = service.manager.work_available = threading.Event()
    published = threading.Event()
    failed = threading.Event()
    cleared = threading.Event()
    service.manager.active_snapshots.side_effect = lambda: event.clear() or [row("a")]

    def publish(*args):
        if not failed.is_set():
            failed.set()
            raise RuntimeError("bridge unavailable")
        published.set()

    bridge.present.side_effect = publish
    bridge.takeAction.return_value = None
    bridge.hide.side_effect = cleared.set
    monitor = NotificationMonitor(service, bridge)
    monitor.start()
    try:
        assert not published.wait(0.05)
        event.set()
        assert failed.wait(2)
        event.set()
        assert published.wait(2)
        service.manager.active_snapshots.side_effect = lambda: event.clear() or []
        event.set()
        assert cleared.wait(2)
    finally:
        monitor.close()
    assert not monitor.thread.is_alive()

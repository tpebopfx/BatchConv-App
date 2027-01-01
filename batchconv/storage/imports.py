"""Session-private selections. The app creates one registry per API token."""

import logging
import re
import shutil
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from ..core.errors import ContractError

_logger = logging.getLogger(__name__)


@dataclass
class Entry:
    name: str
    size: int
    holders: set[str] = field(default_factory=set)
    pending: bool = False


class Imports:
    def __init__(self, root: Path):
        self.root = root
        self.entries: dict[str, Entry] = {}
        self.lock = threading.RLock()

    def path(self, key):
        if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{32}", key):
            raise ValueError("invalid_import_id")
        directory = self.root / key
        source = directory / "source.bin"
        if directory.is_symlink() or source.is_symlink():
            raise ValueError("invalid_import_id")
        return source

    @contextmanager
    def lease(self, key, name):
        holder = "request:" + uuid.uuid4().hex
        try:
            path = self.acquire(key, holder, name)
        except ValueError as exc:
            raise ContractError(str(exc)) from exc
        try:
            yield path
        finally:
            self.release(key, holder)

    def acquire(self, key, holder, name):
        with self.lock:
            path = self.path(key)
            if not path.is_file():
                raise ValueError("import_not_found")
            size = path.stat().st_size
            entry = self.entries.setdefault(key, Entry(name, size))
            if entry.pending or (name, size) != (entry.name, entry.size):
                raise ValueError("source_unavailable")
            entry.holders.add(holder)
            return path

    def release(self, key, holder):
        with self.lock:
            entry = self.entries.get(key)
            if entry:
                entry.holders.discard(holder)
                if entry.pending and not entry.holders:
                    # Deferred cleanup must not change an accepted job into a
                    # failed submission. A later DELETE can retry this entry.
                    try:
                        self.request_delete(key)
                    except OSError as exc:
                        _logger.warning("Pending import cleanup failed (%s)", type(exc).__name__)

    def request_delete(self, key):
        with self.lock:
            directory = self.path(key).parent
            entry = self.entries.get(key)
            if entry:
                entry.pending = True
                if entry.holders:
                    return "pending_delete"
            if directory.exists():
                shutil.rmtree(directory)
            self.entries.pop(key, None)
            return "deleted"

"""Session-private selections. The app creates one registry per API token."""

import re
import shutil
import threading
from dataclasses import dataclass, field
from pathlib import Path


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
                    self.request_delete(key)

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

"""Translate storage and memory errors into stable API codes."""

from __future__ import annotations

import errno
import sqlite3


def resource_error(exc: Exception) -> str | None:
    """Map only confirmed resource failures. Never expose paths or raw driver errors."""
    if isinstance(exc, MemoryError) or isinstance(exc, OSError) and exc.errno == errno.ENOMEM:
        return "insufficient_memory"
    if isinstance(exc, OSError) and exc.errno in (errno.ENOSPC, errno.EDQUOT):
        return "insufficient_storage"
    if isinstance(exc, sqlite3.Error) and getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL:
        return "insufficient_storage"
    return None

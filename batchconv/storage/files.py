"""Filesystem rules shared by upload, output publication and archiving."""

from __future__ import annotations

import stat
from pathlib import Path

from ..core.errors import ContractError


def file_identity(path: Path) -> tuple[int, ...]:
    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise ContractError("source_unavailable") from exc
    if path.parent.is_symlink() or not stat.S_ISREG(info.st_mode):
        raise ContractError("source_unavailable")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def safe_display_name(name: str) -> str:
    # Keep Unicode for display but remove both path separators and control characters.
    name = (name or "uploaded_file").replace("\\", "/").split("/")[-1]
    name = "".join(ch for ch in name if ch.isprintable() and ch not in "\x00\r\n")
    # Keep the exact display label when it fits. It is never a storage path.
    if name not in {"", ".", ".."} and len(name) <= 196 and len(name.encode()) <= 255:
        return name
    suffix = Path(name).suffix[:16]
    stem = Path(name).stem.encode()[:180].decode(errors="ignore").strip(". ")
    return (stem or "uploaded_file") + suffix


def path_is_inside(root: Path, candidate: Path) -> bool:
    root_resolved = root.resolve()
    candidate_resolved = candidate.resolve()
    return candidate_resolved == root_resolved or root_resolved in candidate_resolved.parents

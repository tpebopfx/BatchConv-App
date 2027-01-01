"""Create a bounded archive from verified results supplied by the caller."""

from __future__ import annotations

import os
import shutil
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..core.errors import ContractError
from ..settings import Settings
from .errors import resource_error
from .files import file_identity, safe_display_name


def create_archive(
    settings: Settings,
    job_ids: list[str],
    get_output: Callable[[str], tuple[Path, dict[str, Any]] | None],
) -> tuple[str, Path] | tuple[None, str]:
    """The caller holds the results lock through selection and CRC verification."""
    if not job_ids or len(job_ids) > settings.max_batch_files:
        return None, "invalid_job_count"
    if any(
        not isinstance(item, str)
        or len(item) != 32
        or any(char not in "0123456789abcdef" for char in item.lower())
        for item in job_ids
    ):
        return None, "invalid_job_ids"
    try:
        unique_ids = list(dict.fromkeys(job_ids))
        outputs = []
        total_bytes = 0
        for job_id in unique_ids:
            item = get_output(job_id)
            if not item:
                return None, "job_result_not_ready"
            path, status = item
            total_bytes += file_identity(path)[2]
            if total_bytes > settings.max_archive_bytes:
                return None, "archive_too_large"
            outputs.append((path, status["output_name"]))
        if shutil.disk_usage(settings.archive_dir).free < total_bytes + settings.min_free_bytes:
            return None, "insufficient_storage"
    except ContractError:
        return None, "job_result_not_ready"
    except (MemoryError, OSError) as exc:
        return None, resource_error(exc) or "archive_creation_failed"
    archive_id = uuid.uuid4().hex
    archive_path = settings.archive_dir / f"{archive_id}.zip"
    try:
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            used_names: set[str] = set()
            for path, name in outputs:
                safe_name = safe_display_name(name)
                candidate = safe_name
                counter = 1
                while candidate in used_names:
                    stem, suffix = os.path.splitext(safe_name)
                    candidate = f"{stem}_{counter}{suffix}"
                    counter += 1
                used_names.add(candidate)
                before = file_identity(path)
                archive.write(path, arcname=candidate)
                if before != file_identity(path) or not get_output(path.stem):
                    raise OSError("result_changed")
        if archive_path.stat().st_size <= 0:
            raise OSError("empty archive")
        if archive_path.stat().st_size > settings.max_archive_bytes:
            archive_path.unlink()
            return None, "archive_too_large"
        with zipfile.ZipFile(archive_path) as archive:
            if archive.testzip() is not None:
                raise OSError("bad CRC")
        return archive_id, archive_path
    except Exception as exc:
        archive_path.unlink(missing_ok=True)
        return None, resource_error(exc) or "archive_creation_failed"

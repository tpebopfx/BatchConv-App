"""Bind one short-lived job to an app-private source, without exporting its path."""

from __future__ import annotations

import hashlib
import json
import shutil
import stat
from dataclasses import asdict, dataclass
from pathlib import Path

from ..core.errors import ContractError
from ..core.models import AssetRef, JobSpec
from ..tools.base import ExecutionPlan


def file_identity(path: Path) -> tuple[int, ...]:
    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise ContractError("source_unavailable") from exc
    if path.parent.is_symlink() or not stat.S_ISREG(info.st_mode):
        raise ContractError("source_unavailable")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@dataclass(frozen=True, slots=True)
class LocalSource:
    asset: AssetRef
    path: Path
    identity: tuple[int, ...]

    @classmethod
    def receive(cls, settings, path: Path, name: str, stream):
        """Digest the private upload as it is written. The HTTP owner handles cleanup."""
        if path.name != "source.bin" or path.parent.parent != settings.work_dir or path.parent.is_symlink():
            raise ContractError("source_unavailable")
        digest = hashlib.sha256()
        total = 0
        with path.open("xb") as target:
            while chunk := stream.read(1024 * 1024):
                total += len(chunk)
                if total > settings.max_file_bytes:
                    raise ValueError("file_too_large")
                if shutil.disk_usage(settings.work_dir).free < len(chunk) + settings.min_free_bytes:
                    raise ValueError("insufficient_storage")
                target.write(chunk)
                digest.update(chunk)
        if not total:
            raise ValueError("empty_file")
        identity = file_identity(path)
        if identity[2] != total:
            raise ContractError("source_unavailable")
        return cls(AssetRef(path.parent.name, name, total, digest.hexdigest()), path, identity)

    @classmethod
    def capture(cls, settings, path: Path, name: str, size: int):
        if (
            path.name != "source.bin"
            or path.parent.parent not in (settings.work_dir, settings.import_dir)
            or not 0 < size <= settings.max_file_bytes
        ):
            raise ContractError("source_unavailable")
        identity = file_identity(path)
        if identity[2] != size:
            raise ContractError("source_unavailable")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if file_identity(path) != identity:
            raise ContractError("source_unavailable")
        return cls(AssetRef(path.parent.name, name, size, digest), path, identity)


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class PreparedJob:
    """One-use handle. Files and command arguments are retained only by the creating provider."""

    spec: JobSpec
    provider_id: str
    capability_revision: str
    plan_digest: str
    expires_at: float


def plan_digest(spec: JobSpec, revision: str, plan: ExecutionPlan) -> str:
    binding = [
        spec.schema_version,
        spec.client_request_id,
        spec.module_id,
        spec.operation_id,
        spec.profile_id,
        asdict(spec.source),
        dict(spec.options),
        spec.allow_mpeg4,
        revision,
        asdict(plan),
    ]
    return hashlib.sha256(json.dumps(binding, sort_keys=True, allow_nan=False).encode()).hexdigest()

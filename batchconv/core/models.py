"""Local v1 value objects. Transport, commands and filesystem paths stay outside."""

import math
import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from types import MappingProxyType

from .errors import ContractError


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch("[a-z][a-z0-9_]{0,63}", value):
        raise ContractError("invalid_identifier")
    return value


@dataclass(frozen=True, slots=True)
class AssetRef:
    asset_id: str
    display_name: str
    size_bytes: int
    sha256: str

    def __post_init__(self):
        name = self.display_name
        if (
            not isinstance(self.asset_id, str)
            or not re.fullmatch("[0-9a-f]{32}", self.asset_id)
            or not isinstance(name, str)
            or not name.isprintable()
            or not 1 <= len(name) <= 196
            or name in {".", ".."}
            or "/" in name
            or "\\" in name
            or type(self.size_bytes) is not int
            or not 0 < self.size_bytes <= 2**63 - 1
            or not isinstance(self.sha256, str)
            or not re.fullmatch("[0-9a-f]{64}", self.sha256)
        ):
            raise ContractError("invalid_source_or_job")


@dataclass(frozen=True, slots=True)
class JobSpec:
    module_id: str
    operation_id: str
    source: AssetRef
    profile_id: str | None = None
    options: Mapping[str, str | bool | int] = field(default_factory=dict)
    allow_mpeg4: bool = False
    client_request_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    schema_version: int = 1

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ContractError("unsupported_schema")
        identifier(self.module_id)
        identifier(self.operation_id)
        if self.profile_id is not None:
            identifier(self.profile_id)
        if not isinstance(self.source, AssetRef) or type(self.allow_mpeg4) is not bool:
            raise ContractError("invalid_request")
        if not isinstance(self.client_request_id, str) or not re.fullmatch(
            "[0-9a-f]{32}", self.client_request_id
        ):
            raise ContractError("invalid_request")
        if not isinstance(self.options, Mapping) or len(self.options) > 16:
            raise ContractError("invalid_options")
        values = dict(self.options)
        for key, value in values.items():
            if not isinstance(key, str) or not re.fullmatch("[a-z][a-z0-9_]{0,63}", key):
                raise ContractError("invalid_options")
            if (
                type(value) not in (str, int, bool)
                or (isinstance(value, str) and len(value) > 64)
                or (type(value) is int and abs(value) > 2**63 - 1)
            ):
                raise ContractError("invalid_options")
        object.__setattr__(self, "options", MappingProxyType(values))


@dataclass(frozen=True, slots=True)
class JobRef:
    provider_id: str
    job_id: str

    def __post_init__(self):
        identifier(self.provider_id)
        if not isinstance(self.job_id, str) or not re.fullmatch("[0-9a-f]{32}", self.job_id):
            raise ContractError("job_not_found")


@dataclass(frozen=True, slots=True)
class JobSnapshot:
    ref: JobRef
    revision: int
    status: str
    stage: str
    progress: float | None
    can_pause: bool
    can_resume: bool
    can_cancel: bool
    output_bytes: int
    error_code: str | None
    updated_at: str
    operation_id: str
    module_id: str
    elapsed_seconds: float
    eta_seconds: float | None

    def __post_init__(self):
        if (
            not isinstance(self.ref, JobRef)
            or type(self.revision) is not int
            or self.revision < 1
            or self.status
            not in ("queued", "processing", "paused", "cancelling", "cancelled", "failed", "completed")
            or (
                self.progress is not None
                and (type(self.progress) not in (float, int) or not 0 <= self.progress <= 1)
            )
            or any(type(v) is not bool for v in (self.can_pause, self.can_resume, self.can_cancel))
            or type(self.output_bytes) is not int
            or self.output_bytes < 0
        ):
            raise ContractError("invalid_snapshot")
        for seconds in (self.elapsed_seconds, self.eta_seconds if self.eta_seconds is not None else 0):
            if (
                type(seconds) not in (float, int)
                or not 0 <= seconds <= 2**63 - 1
                or not math.isfinite(seconds)
            ):
                raise ContractError("invalid_snapshot")
        try:
            if datetime.fromisoformat(self.updated_at).utcoffset() != timedelta(0):
                raise ContractError("invalid_snapshot")
        except (ValueError, TypeError) as exc:
            raise ContractError("invalid_snapshot") from exc
        identifier(self.stage)
        identifier(self.operation_id)
        identifier(self.module_id)

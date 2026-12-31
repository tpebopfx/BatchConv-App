from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass
from weakref import WeakKeyDictionary

from ..core.errors import ContractError
from ..core.models import JobRef, JobSpec
from ..tools.base import ExecutionPlan
from .base import ProviderCapabilities
from .preparation import LocalSource, PreparedJob, file_identity, plan_digest


@dataclass(frozen=True, slots=True)
class Submission:
    ref: JobRef
    profile_id: str
    output_name: str
    plan: dict


@dataclass(frozen=True, slots=True)
class _Pending:
    source: LocalSource
    plan: ExecutionPlan
    retain_import: bool


class LocalComputeProvider:
    def __init__(self, available: bool, *, formats=None, manager=None, probe=None):
        self.manager = manager
        self._probe = probe
        self._pending = WeakKeyDictionary()
        self._guard = threading.Lock()
        self.formats = formats
        self.available = bool(available)

    def capabilities(self) -> ProviderCapabilities:
        runtime = self.formats
        if runtime is None:
            return ProviderCapabilities(
                "local",
                "On this device",
                self.available,
                "local_ffmpeg",
                None if self.available else "ffmpeg_unavailable",
            )
        profiles = tuple(profile.profile_id for profile in runtime.all())
        available = bool(runtime.ffmpeg_path)
        controls = ("pause", "resume", "cancel") if os.name == "posix" and available else ("cancel",)
        limits = (
            tuple(
                (key, getattr(self.manager.settings, key))
                for key in (
                    "max_file_bytes",
                    "max_batch_files",
                    "max_pending_bytes",
                    "max_output_bytes",
                    "max_image_pixels",
                    "max_active_jobs",
                )
            )
            if self.manager
            else ()
        )
        revision = hashlib.sha256(
            json.dumps(
                [
                    runtime.ffmpeg_path,
                    [repr(profile) for profile in runtime.all()],
                    controls,
                    limits,
                    *(
                        sorted(group)
                        for group in (runtime.encoders, runtime.decoders, runtime.muxers, runtime.demuxers)
                    ),
                ],
                default=str,
            ).encode()
        ).hexdigest()
        return ProviderCapabilities(
            provider_id="local",
            label="On this device",
            available=available,
            mode="local_ffmpeg",
            reason=None if available else "ffmpeg_unavailable",
            availability="ready" if available else "degraded" if profiles else "disabled",
            profiles=profiles,
            capability_revision=revision,
            controls=controls,
            limits=limits,
        )

    def build_handoff(self, manifest: dict) -> dict:
        raise RuntimeError("local_provider_does_not_build_cloud_handoffs")

    def analyze(self, path, name):
        if self._probe is None:
            raise ContractError("analysis_unavailable")
        return self._probe(path, name, self.formats.ffmpeg_path)

    def prepare(self, spec: JobSpec, source: LocalSource, *, retain_import=False) -> PreparedJob:
        if self.manager is None or self.formats is None:
            raise ContractError("provider_unavailable")
        settings = self.manager.settings
        path = source.path
        if (
            spec.source != source.asset
            or not 0 < spec.source.size_bytes <= settings.max_file_bytes
            or source.identity[2] != spec.source.size_bytes
            or path.name != "source.bin"
            or path.parent.name != spec.source.asset_id
            or path.parent.parent not in (settings.work_dir, settings.import_dir)
            or file_identity(path) != source.identity
        ):
            raise ContractError("source_unavailable")
        tools = self.manager.tools
        normalized = tools.normalize(spec)
        tool = tools.resolve(normalized.module_id, normalized.operation_id)
        capabilities = self.capabilities()
        analysis = self.analyze(path, normalized.source.display_name) if tool.requires_probe else None
        plan = tool.plan(normalized, self.formats, analysis)
        if plan.profile.engine != tool.requirements(normalized):
            raise ContractError("invalid_output_profile")
        revision = capabilities.capability_revision
        token = PreparedJob(
            normalized,
            capabilities.provider_id,
            revision,
            plan_digest(normalized, revision, plan),
            time.monotonic() + 60,
        )
        # Hold the private plan only as long as this request holds its handle.
        with self._guard:
            self._pending[token] = _Pending(source, plan, retain_import)
        return token

    def submit(self, prepared: PreparedJob) -> Submission:
        with self._guard:
            pending = self._pending.pop(prepared, None)
        if pending is None or prepared.expires_at <= time.monotonic():
            raise ContractError("invalid_preparation")
        if prepared.capability_revision != self.capabilities().capability_revision:
            raise ContractError("capabilities_changed")
        source, plan = pending.source, pending.plan
        if file_identity(source.path) != source.identity:
            raise ContractError("source_unavailable")
        spec = prepared.spec
        metadata = plan.metadata()
        queued = self.manager.enqueue(
            spec.source.display_name,
            plan.profile,
            source.path,
            spec.source.size_bytes,
            job_type=spec.operation_id,
            provider=prepared.provider_id,
            job_metadata=metadata,
            retain_import=pending.retain_import,
            module_id=spec.module_id,
            source_identity=source.identity,
        )
        return Submission(
            JobRef(prepared.provider_id, queued["job_id"]),
            plan.profile.profile_id,
            queued["output_name"],
            {key: value for key, value in metadata.items() if key != "source_analysis"},
        )

    def _key(self, ref: JobRef) -> str:
        if ref.provider_id != "local" or self.manager is None:
            raise ContractError("invalid_provider")
        return ref.job_id

    def status(self, ref: JobRef):
        self._key(ref)
        return self.manager.snapshot(ref)

    def legacy_status(self, ref: JobRef):
        return self.manager.status(self._key(ref))

    def control(self, ref: JobRef, action: str):
        return self.manager.control(self._key(ref), action)

    def artifact(self, ref: JobRef):
        # Only the private, verified result is available via JobManager.
        return self.manager.get_output(self._key(ref))

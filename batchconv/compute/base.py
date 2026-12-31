from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ..core.models import JobRef, JobSnapshot, JobSpec
    from .local import Submission
    from .preparation import LocalSource, PreparedJob


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    provider_id: str
    label: str
    available: bool
    mode: str
    reason: str | None = None
    # The legacy 'available' field is the encoder flag, not transport readiness.
    provider_kind: str = "local"
    availability: str = "ready"
    profiles: tuple[str, ...] = ()
    capability_revision: str = ""
    version: int = 1
    controls: tuple[str, ...] = ()
    limits: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        # Five-argument legacy constructors have no profile inventory.
        if not self.available and self.availability == "ready":
            object.__setattr__(self, "availability", "degraded" if self.profiles else "disabled")


class ComputeProvider(Protocol):
    """Provider capability contract; providers never receive arbitrary FFmpeg argv."""

    def capabilities(self) -> ProviderCapabilities: ...

    def build_handoff(self, manifest: dict[str, Any]) -> dict[str, Any]: ...


class ExecutingProvider(Protocol):
    """The local executing interface, separate from the historical ComputeProvider facade."""

    def capabilities(self) -> ProviderCapabilities: ...
    def analyze(self, path, name) -> dict: ...
    def prepare(self, spec: JobSpec, source: LocalSource, *, retain_import: bool = False) -> PreparedJob: ...
    def submit(self, prepared: PreparedJob) -> Submission: ...
    def status(self, ref: JobRef) -> JobSnapshot | None: ...
    def legacy_status(self, ref: JobRef) -> dict | None: ...
    def control(self, ref: JobRef, action: str) -> tuple[bool, str]: ...
    def artifact(self, ref: JobRef): ...


class ManualHandoffProvider(Protocol):
    """Preparation only. No cloud execution handle, progress or control."""

    def capabilities(self) -> ProviderCapabilities: ...
    def single(self, spec: JobSpec) -> dict: ...
    def bundle(self, specs: list[JobSpec], locale: str) -> dict: ...
    def describe(self, name: str, stream) -> dict: ...

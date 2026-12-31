"""The module decides what to do. The worker owns paths, processes and publication."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from ..core.models import JobSpec
    from ..formats import FormatProfile, FormatRegistry


@dataclass(frozen=True, slots=True)
class ToolDescriptor:
    module_id: str
    operations: tuple[str, ...]
    input_kinds: tuple[str, ...]
    label_key: str
    version: int = 1


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    """Trusted, private plan. Store a snapshot, not a reference to mutable probe data."""

    profile: FormatProfile
    metadata_json: str = "{}"

    def metadata(self) -> dict:
        return json.loads(self.metadata_json)


class MediaContext(Protocol):
    def image(self) -> tuple[int, int]: ...
    def media(self, *, two_pass: bool) -> None: ...
    def verify_image(self, size: tuple[int, int]) -> None: ...
    def verify_media(self) -> None: ...


class ToolModule(Protocol):
    requires_probe: bool
    descriptor: ToolDescriptor

    def validate(self, spec: JobSpec) -> JobSpec: ...
    def requirements(self, spec: JobSpec) -> str: ...
    def plan(self, spec: JobSpec, formats: FormatRegistry, analysis: dict | None) -> ExecutionPlan: ...
    def run(self, profile: FormatProfile, operation: str, context: MediaContext): ...
    def verify(self, profile: FormatProfile, candidate, context: MediaContext) -> None: ...

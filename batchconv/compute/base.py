from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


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


class ComputeProvider(Protocol):
    """Provider capability contract; providers never receive arbitrary FFmpeg argv."""

    def capabilities(self) -> ProviderCapabilities: ...

    def build_handoff(self, manifest: dict[str, Any]) -> dict[str, Any]: ...

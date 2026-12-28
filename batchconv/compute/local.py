from __future__ import annotations

from .base import ProviderCapabilities


class LocalComputeProvider:
    def __init__(self, available: bool):
        self.available = bool(available)

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id="local",
            label="On this device",
            available=self.available,
            mode="local_ffmpeg",
            reason=None if self.available else "ffmpeg_unavailable",
        )

    def build_handoff(self, manifest: dict) -> dict:
        raise RuntimeError("local_provider_does_not_build_cloud_handoffs")

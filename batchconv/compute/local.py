from __future__ import annotations

import hashlib
import json

from .base import ProviderCapabilities


class LocalComputeProvider:
    def __init__(self, available: bool, *, formats=None):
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
        revision = hashlib.sha256(
            json.dumps(
                [
                    runtime.ffmpeg_path,
                    profiles,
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
        )

    def build_handoff(self, manifest: dict) -> dict:
        raise RuntimeError("local_provider_does_not_build_cloud_handoffs")

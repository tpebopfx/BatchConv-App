from __future__ import annotations

from typing import Any

from ..handoff import checked_encoder_manifest
from .base import ProviderCapabilities

COLAB_NOTEBOOK_URL = "https://colab.research.google.com/#create=true"


class ColabNotebookProvider:
    """Interactive official-notebook handoff, never a tunnel or public HTTP worker."""

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id="colab_notebook",
            label="Google Colab notebook",
            available=True,
            mode="manual_handoff",
            reason="The user uploads the source and manifest in the official Colab interface.",
        )

    def build_handoff(self, manifest: dict[str, Any]) -> dict[str, Any]:
        return checked_encoder_manifest(manifest)

from __future__ import annotations

from typing import Any

from ..encoder import build_colab_manifest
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
        if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
            raise ValueError("unsupported_manifest_schema")
        source = manifest.get("source") or {}
        job = manifest.get("job") or {}
        if not isinstance(source, dict) or not isinstance(job, dict):
            raise ValueError("invalid_manifest")
        # Re-validate every option and copy only the closed public schema.
        safe = build_colab_manifest(
            str(source.get("name", "")),
            int(source.get("size_bytes", 0)),
            str(job.get("type", "")),
            manifest.get("options") or {},
            str(source.get("sha256", "")),
        )
        safe["notebook_url"] = COLAB_NOTEBOOK_URL
        return safe

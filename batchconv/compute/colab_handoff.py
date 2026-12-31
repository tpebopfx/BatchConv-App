from __future__ import annotations

from typing import Any

from ..core.errors import ContractError
from ..encoder import build_colab_manifest
from ..handoff import batch, checked_encoder_manifest, converter_item, describe_source, encoder_item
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
            provider_kind="manual_handoff",
            availability="manual",
            reason="The user uploads the source and manifest in the official Colab interface.",
        )

    def build_handoff(self, manifest: dict[str, Any]) -> dict[str, Any]:
        return checked_encoder_manifest(manifest)

    @staticmethod
    def describe(name, stream):
        return describe_source(name, stream)

    def single(self, spec):
        if spec.module_id != "encoder":
            raise ContractError("unsupported_module")
        source = spec.source
        manifest = build_colab_manifest(
            source.display_name, source.size_bytes, spec.operation_id, dict(spec.options), source.sha256
        )
        return self.build_handoff(manifest)

    def item(self, spec):
        asset = spec.source
        source = dict(name=asset.display_name, sha256=asset.sha256, size_bytes=asset.size_bytes)
        if spec.module_id == "converter" and spec.operation_id == "convert" and not spec.options:
            return converter_item(source, spec.profile_id)
        if spec.module_id == "encoder":
            return encoder_item(source, spec.operation_id, dict(spec.options))
        raise ContractError("unsupported_module")

    def bundle(self, specs, locale):
        return batch([self.item(spec) for spec in specs], locale)

"""Only explicitly constructed, application-scoped providers are reachable."""

from collections.abc import Mapping
from types import MappingProxyType

from ..core.errors import ContractError
from ..core.models import identifier


class ProviderRegistry(Mapping):
    def __init__(self, providers):
        entries = {}
        self._kinds = {}
        for provider in providers:
            caps = provider.capabilities()
            key = identifier(caps.provider_id)
            if key in entries or caps.provider_kind not in ("local", "manual_handoff"):
                raise ContractError("invalid_provider")
            entries[key] = provider
            self._kinds[key] = caps.provider_kind
        self._providers = MappingProxyType(entries)

    def __iter__(self):
        return iter(self._providers)

    def __len__(self):
        return len(self._providers)

    def __getitem__(self, key):
        return self._providers[key]

    def resolve(self, key, kind):
        if not isinstance(key, str) or key not in self:
            raise ContractError("invalid_provider")
        provider = self[key]
        if self._kinds[key] != kind:
            raise ContractError("unsupported_provider_operation")
        return provider

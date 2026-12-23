"""Simple in-memory registries for M0 draft.

Not wired into runtime. Intended to validate the contract shape and support
conformance tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import Capability, ProviderAdapter


class RegistryError(ValueError):
    pass


@dataclass
class ProviderRegistry:
    _providers: dict[str, ProviderAdapter] = field(default_factory=dict)

    def register(self, provider: ProviderAdapter) -> None:
        if not provider.provider_id:
            raise RegistryError("provider_id is required")
        if provider.provider_id in self._providers:
            raise RegistryError(f"provider already registered: {provider.provider_id}")
        self._providers[provider.provider_id] = provider

    def get(self, provider_id: str) -> ProviderAdapter:
        try:
            return self._providers[provider_id]
        except KeyError as exc:
            raise RegistryError(f"unknown provider: {provider_id}") from exc

    def list(self) -> list[ProviderAdapter]:
        return list(self._providers.values())


@dataclass
class CapabilityRegistry:
    _capabilities: dict[str, Capability] = field(default_factory=dict)

    def register(self, capability: Capability) -> None:
        if not capability.id:
            raise RegistryError("capability id is required")
        if capability.id in self._capabilities:
            raise RegistryError(f"capability already registered: {capability.id}")
        self._capabilities[capability.id] = capability

    def get(self, capability_id: str) -> Capability:
        try:
            return self._capabilities[capability_id]
        except KeyError as exc:
            raise RegistryError(f"unknown capability: {capability_id}") from exc

    def list(self) -> list[Capability]:
        return list(self._capabilities.values())

    def list_for_domain(self, domain: str) -> list[Capability]:
        return [c for c in self._capabilities.values() if c.domain == domain]

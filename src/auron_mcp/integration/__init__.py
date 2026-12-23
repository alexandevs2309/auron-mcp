"""Draft integration contracts (M0).

This package is an additive, non-breaking scaffold for the multisector direction.
It is NOT wired into the runtime server yet and MUST NOT be treated as a stable
public API. Existing `auron_*` tools/adapters remain the active runtime path.
"""

from .contracts import (
    Capability,
    CapabilityResult,
    ConnectionContext,
    DomainModule,
    ProviderAdapter,
)
from .registry import CapabilityRegistry, ProviderRegistry

__all__ = [
    "Capability",
    "CapabilityRegistry",
    "CapabilityResult",
    "ConnectionContext",
    "DomainModule",
    "ProviderAdapter",
    "ProviderRegistry",
]

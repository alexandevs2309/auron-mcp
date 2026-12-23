"""Neutral integration contracts (M0 draft).

Goal: allow domain modules and providers to be registered without coupling MCP
Core to AURON Beauty. This is a draft scaffold only.

Design constraints:
- No AURON-specific business types.
- No model-supplied identity/tenant authority.
- Capabilities are explicit; unsupported capabilities must not be exposed.
- Provider credentials/config are connection-scoped (not global).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class Capability:
    """A named operation a provider/domain can expose."""

    id: str  # e.g. "beauty.appointments.read" or "generic.customers.read"
    domain: str
    action: str  # read/write/execute
    description: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ConnectionContext:
    """Authorized execution scope. Never derived from model input."""

    organization_id: str
    tenant_id: str
    user_id: str
    provider_id: str
    connection_id: str
    domain: str
    permissions: frozenset[str] = frozenset()


@dataclass(frozen=True)
class CapabilityResult:
    ok: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@runtime_checkable
class ProviderAdapter(Protocol):
    """Provider contract (draft). Implementations are sector/provider-specific."""

    provider_id: str
    domain: str

    def capabilities(self) -> list[Capability]:
        """Return capabilities supported by this provider instance."""

    async def invoke(
        self, capability_id: str, payload: dict[str, Any], context: ConnectionContext
    ) -> CapabilityResult:
        """Execute a capability within an already-authorized context."""


@runtime_checkable
class DomainModule(Protocol):
    """Domain module contract (draft). Registers capabilities for a domain."""

    domain: str

    def capabilities(self) -> list[Capability]:
        """Return domain capability definitions."""

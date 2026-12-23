from auron_mcp.integration.auron_beauty import (
    AURON_BEAUTY_DOMAIN,
    AURON_BEAUTY_PROVIDER_ID,
    auron_beauty_capabilities,
)
from auron_mcp.integration.contracts import Capability
from auron_mcp.integration.registry import CapabilityRegistry, ProviderRegistry


class SyntheticRetailProvider:
    provider_id = "synthetic-retail"
    domain = "retail"

    def capabilities(self):
        return [Capability(id="retail.products.read", domain="retail", action="read")]

    async def invoke(self, capability_id, payload, context):
        return None


class AuronBeautyReferenceProvider:
    """Metadata-only reference provider (no runtime wiring)."""

    provider_id = AURON_BEAUTY_PROVIDER_ID
    domain = AURON_BEAUTY_DOMAIN

    def capabilities(self):
        return auron_beauty_capabilities()

    async def invoke(self, capability_id, payload, context):
        raise NotImplementedError("reference catalog only; runtime remains auron_* tools")


def test_auron_beauty_reference_catalog_has_current_tool_surface():
    caps = auron_beauty_capabilities()
    assert len(caps) == 29
    assert all(c.domain == "beauty" for c in caps)
    assert len({c.id for c in caps}) == 29


def test_auron_beauty_coexists_with_other_domain_provider():
    providers = ProviderRegistry()
    providers.register(AuronBeautyReferenceProvider())
    providers.register(SyntheticRetailProvider())

    caps = CapabilityRegistry()
    for provider in providers.list():
        for cap in provider.capabilities():
            caps.register(cap)

    assert {p.provider_id for p in providers.list()} == {"auron-beauty", "synthetic-retail"}
    assert caps.get("beauty.appointments.today.read").domain == "beauty"
    assert caps.get("retail.products.read").domain == "retail"

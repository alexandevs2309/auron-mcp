"""M0 contract draft tests (additive, no runtime wiring).

These tests prove the neutral contract can be used without importing AURON
Beauty-specific adapter logic.
"""

from auron_mcp.integration import (
    Capability,
    CapabilityRegistry,
    CapabilityResult,
    ConnectionContext,
    ProviderRegistry,
)


class SyntheticCRMProvider:
    provider_id = "synthetic-crm"
    domain = "crm"

    def capabilities(self):
        return [
            Capability(
                id="crm.contacts.read",
                domain="crm",
                action="read",
                description="List contacts (synthetic).",
            )
        ]

    async def invoke(self, capability_id, payload, context):
        if capability_id != "crm.contacts.read":
            return CapabilityResult(ok=False, error="unsupported_capability")
        # prove context is connection-scoped and no AURON concepts required
        return CapabilityResult(
            ok=True,
            data={
                "provider_id": context.provider_id,
                "connection_id": context.connection_id,
                "tenant_id": context.tenant_id,
                "results": [{"id": "c1", "name": payload.get("q", "")}],
            },
        )


class SyntheticBeautyProvider:
    provider_id = "synthetic-beauty"
    domain = "beauty"

    def capabilities(self):
        return [Capability(id="beauty.appointments.read", domain="beauty", action="read")]

    async def invoke(self, capability_id, payload, context):
        return CapabilityResult(ok=True, data={"items": [], "capability_id": capability_id})


def test_provider_registry_supports_two_providers_same_or_different_domain():
    reg = ProviderRegistry()
    reg.register(SyntheticCRMProvider())
    reg.register(SyntheticBeautyProvider())

    assert {p.provider_id for p in reg.list()} == {"synthetic-crm", "synthetic-beauty"}
    assert reg.get("synthetic-crm").domain == "crm"
    assert reg.get("synthetic-beauty").domain == "beauty"


async def test_synthetic_provider_invocation_without_auron_beauty():
    provider = SyntheticCRMProvider()
    ctx = ConnectionContext(
        organization_id="org-1",
        tenant_id="tenant-1",
        user_id="user-1",
        provider_id="synthetic-crm",
        connection_id="conn-1",
        domain="crm",
        permissions=frozenset({"crm.contacts.read"}),
    )

    result = await provider.invoke("crm.contacts.read", {"q": "ana"}, ctx)

    assert result.ok is True
    assert result.data["provider_id"] == "synthetic-crm"
    assert result.data["connection_id"] == "conn-1"
    assert result.data["results"][0]["name"] == "ana"


async def test_unsupported_capability_is_rejected_by_provider():
    provider = SyntheticCRMProvider()
    ctx = ConnectionContext(
        organization_id="org-1",
        tenant_id="tenant-1",
        user_id="user-1",
        provider_id="synthetic-crm",
        connection_id="conn-1",
        domain="crm",
        permissions=frozenset(),
    )

    result = await provider.invoke("crm.contacts.write", {}, ctx)

    assert result.ok is False
    assert result.error == "unsupported_capability"


def test_capability_registry_filters_by_domain():
    reg = CapabilityRegistry()
    reg.register(Capability(id="crm.contacts.read", domain="crm", action="read"))
    reg.register(Capability(id="beauty.appointments.read", domain="beauty", action="read"))

    assert [c.id for c in reg.list_for_domain("crm")] == ["crm.contacts.read"]
    assert [c.id for c in reg.list_for_domain("beauty")] == ["beauty.appointments.read"]

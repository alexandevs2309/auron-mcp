import pytest
from mcp.server import MCPServer

from auron_mcp.adapters.mock import MockAuronAdapter
from auron_mcp.audit import AuditLogger
from auron_mcp.auth import AuronIdentity
from auron_mcp.context import new_context
from auron_mcp.integration.auron_beauty import auron_beauty_capabilities
from auron_mcp.integration.tool_catalog import AURON_TOOL_CAPABILITY_CATALOG, catalog_by_tool_name
from auron_mcp.policy import PolicyEngine
from auron_mcp.policy.roles import permissions_for_role
from auron_mcp.ratelimit import InMemoryBackend, RateLimiter
from auron_mcp.server import PREVIEW_WRITE_PAIRS, register_tools
from auron_mcp.tools import AuronTools
from auron_mcp.writes import ConfirmationTokenStore, IdempotencyStore


def _all_caps():
    return {c.id for c in auron_beauty_capabilities()}


def _register(supported):
    server = MCPServer("test")
    tools, _ = _make_tools()
    names = set(register_tools(server, supported_capability_ids=supported, tools_instance=tools))
    return names


def _pair_caps(pair):
    catalog = catalog_by_tool_name()
    preview, write = pair
    return catalog[preview].capability_id, catalog[write].capability_id


def _all_pairs_present(names):
    for preview, write in PREVIEW_WRITE_PAIRS:
        assert preview in names
        assert write in names


def test_all_preview_write_pairs_registered_when_all_supported():
    names = _register(_all_caps())
    _all_pairs_present(names)


def test_write_supported_preview_missing_suppresses_write():
    for pair in PREVIEW_WRITE_PAIRS:
        preview, write = pair
        preview_cap, _write_cap = _pair_caps(pair)
        supported = _all_caps() - {preview_cap}
        names = _register(supported)
        assert write not in names, pair
        assert preview not in names, pair


def test_preview_supported_write_missing_suppresses_write_operation():
    for pair in PREVIEW_WRITE_PAIRS:
        preview, write = pair
        _preview_cap, write_cap = _pair_caps(pair)
        supported = _all_caps() - {write_cap}
        names = _register(supported)
        assert write not in names, pair
        # atomic pair: preview also not exposed when write is unsupported
        assert preview not in names, pair


def test_no_capabilities_supported_registers_no_dependent_tools():
    names = _register(set())
    assert names == set()


def test_independent_read_capabilities_register_normally():
    supported = {
        "beauty.sales.summary.read",
        "beauty.appointments.today.read",
        "beauty.platform.capabilities.read",
    }
    names = _register(supported)
    assert names == {
        "auron_sales_summary",
        "auron_appointments_today",
        "auron_capabilities",
    }


def test_all_pairs_accounted_for_in_catalog():
    catalog = catalog_by_tool_name()
    pair_names = {name for pair in PREVIEW_WRITE_PAIRS for name in pair}
    # every write-mapped tool that depends on confirmation should be in a pair
    write_tools = {m.tool_name for m in AURON_TOOL_CAPABILITY_CATALOG if m.write}
    preview_tools = {m.tool_name for m in AURON_TOOL_CAPABILITY_CATALOG if m.tool_name.startswith("auron_preview_")}
    assert write_tools.issubset(pair_names)
    assert preview_tools.issubset(pair_names)
    assert pair_names == write_tools | preview_tools
    for preview, write in PREVIEW_WRITE_PAIRS:
        assert preview in catalog
        assert write in catalog
        assert catalog[write].write is True
        assert catalog[preview].write is False


def _make_tools():
    adapter = MockAuronAdapter(role="CLIENT_ADMIN")
    policy = PolicyEngine()
    audit = AuditLogger(log_path=None, sink=lambda *_: None)
    limiter = RateLimiter(max_calls=100, window_seconds=60, backend=InMemoryBackend())
    confirmations = ConfirmationTokenStore(ttl_seconds=300)
    idempotency = IdempotencyStore(ttl_seconds=3600, max_entries=100)
    tools = AuronTools(adapter, policy, audit, rate_limiter=limiter, confirmations=confirmations, idempotency=idempotency)
    ident = AuronIdentity(user_id='u-1', email='u@test', tenant_id='t-1', role='CLIENT_ADMIN',
        permissions=permissions_for_role('CLIENT_ADMIN'))
    return tools, new_context(ident, trace_id='trace-test')


async def test_full_preview_confirm_write_flow_create_appointment():
    from auron_mcp import config
    old = config.settings.read_only
    object.__setattr__(config.settings, 'read_only', False)
    try:
        tools, ctx = _make_tools()
        payload = {"client": "c1", "stylist": "s1", "date_time": "2026-12-23T10:00:00Z"}
        preview = await tools.preview_create_appointment(ctx, payload)
        assert "confirmation_token" in preview
        created = await tools.create_appointment(
            ctx, payload, idempotency_key="idem-1", confirmation_token=preview["confirmation_token"]
        )
        assert created["status"] == "scheduled"
    finally:
        object.__setattr__(config.settings, 'read_only', old)


async def test_reject_nonexistent_expired_reused_tokens():
    import asyncio

    from auron_mcp import config
    from auron_mcp.errors import ConfirmationError
    old = config.settings.read_only
    object.__setattr__(config.settings, 'read_only', False)
    try:
        tools, ctx = _make_tools()
        payload = {"client": "c1", "stylist": "s1", "date_time": "2026-12-23T10:00:00Z"}

        # nonexistent
        with pytest.raises(ConfirmationError) as e:
            await tools.create_appointment(ctx, payload, idempotency_key="idem-x", confirmation_token="nope")
        assert e.value.reason == "unknown"

        # reused
        preview = await tools.preview_create_appointment(ctx, payload)
        token = preview["confirmation_token"]
        await tools.create_appointment(ctx, payload, idempotency_key="idem-a", confirmation_token=token)
        with pytest.raises(ConfirmationError) as e:
            await tools.create_appointment(ctx, payload, idempotency_key="idem-b", confirmation_token=token)
        assert e.value.reason == "unknown"  # consumed token becomes unknown

        # expired
        tools.confirmations = ConfirmationTokenStore(ttl_seconds=0)
        preview2 = await tools.preview_create_appointment(ctx, payload)
        await asyncio.sleep(0.01)
        with pytest.raises(ConfirmationError) as e:
            await tools.create_appointment(ctx, payload, idempotency_key="idem-c", confirmation_token=preview2["confirmation_token"])
        assert e.value.reason == "expired"
    finally:
        object.__setattr__(config.settings, 'read_only', old)

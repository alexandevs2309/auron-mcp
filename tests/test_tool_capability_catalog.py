from auron_mcp.integration.auron_beauty import auron_beauty_capabilities
from auron_mcp.integration.tool_catalog import AURON_TOOL_CAPABILITY_CATALOG, catalog_by_tool_name
from auron_mcp.server import mcp


def test_catalog_matches_registered_server_tools():
    server_tools = set(mcp._tool_manager._tools.keys())
    catalog_tools = {m.tool_name for m in AURON_TOOL_CAPABILITY_CATALOG}

    assert catalog_tools == server_tools
    assert len(AURON_TOOL_CAPABILITY_CATALOG) == 29


def test_catalog_matches_auron_beauty_reference_capabilities():
    cap_ids = {c.id for c in auron_beauty_capabilities()}
    catalog_cap_ids = {m.capability_id for m in AURON_TOOL_CAPABILITY_CATALOG}

    assert catalog_cap_ids == cap_ids


def test_catalog_entries_are_unique_and_namespaced():
    names = [m.tool_name for m in AURON_TOOL_CAPABILITY_CATALOG]
    caps = [m.capability_id for m in AURON_TOOL_CAPABILITY_CATALOG]
    assert len(names) == len(set(names))
    assert len(caps) == len(set(caps))
    assert all(c.startswith("beauty.") for c in caps)
    assert all(name.startswith("auron_") for name in names)


def test_write_capabilities_marked_write():
    by_name = catalog_by_tool_name()
    for mapping in by_name.values():
        if mapping.write:
            assert mapping.capability_id.endswith(".write")
        else:
            assert ".preview" in mapping.capability_id or mapping.capability_id.endswith(".read")


def test_register_tools_filters_by_supported_capabilities():
    from mcp.server import MCPServer

    from auron_mcp.adapters.mock import MockAuronAdapter
    from auron_mcp.audit import AuditLogger
    from auron_mcp.policy import PolicyEngine
    from auron_mcp.ratelimit import InMemoryBackend, RateLimiter
    from auron_mcp.server import register_tools
    from auron_mcp.tools import AuronTools
    from auron_mcp.writes import ConfirmationTokenStore, IdempotencyStore

    server = MCPServer("test")
    tools = AuronTools(
        MockAuronAdapter(), PolicyEngine(), AuditLogger(log_path=None, sink=lambda *_: None),
        rate_limiter=RateLimiter(max_calls=100, window_seconds=60, backend=InMemoryBackend()),
        confirmations=ConfirmationTokenStore(ttl_seconds=300),
        idempotency=IdempotencyStore(ttl_seconds=3600, max_entries=100),
    )
    registered = register_tools(server, supported_capability_ids={
        "beauty.sales.summary.read",
        "beauty.appointments.today.read",
    }, tools_instance=tools)

    assert set(registered) == {"auron_sales_summary", "auron_appointments_today"}
    assert set(server._tool_manager._tools.keys()) == {"auron_sales_summary", "auron_appointments_today"}
    assert tools.supported_capability_ids == {"beauty.sales.summary.read", "beauty.appointments.today.read"}


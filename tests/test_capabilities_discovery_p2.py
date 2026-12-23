import pytest
from mcp.server import MCPServer

from auron_mcp.adapters.mock import MockAuronAdapter
from auron_mcp.audit import AuditLogger
from auron_mcp.auth import AuronIdentity
from auron_mcp.context import new_context
from auron_mcp.integration.auron_beauty import auron_beauty_capabilities
from auron_mcp.policy import PolicyEngine
from auron_mcp.policy.roles import permissions_for_role
from auron_mcp.ratelimit import InMemoryBackend, RateLimiter
from auron_mcp.server import register_tools
from auron_mcp.tools import AuronTools
from auron_mcp.writes import ConfirmationTokenStore, IdempotencyStore


def _ctx(role="CLIENT_ADMIN", tenant="t-1", user="u-1"):
    ident = AuronIdentity(
        user_id=user, email="u@test", tenant_id=tenant, role=role,
        permissions=permissions_for_role(role),
    )
    return new_context(ident, trace_id="trace-test")


def _make_tools(role="CLIENT_ADMIN", supported_capability_ids=None, sink=None):
    adapter = MockAuronAdapter(role=role)
    policy = PolicyEngine()
    events = []
    audit_sink = sink or (lambda line: events.append(line))
    audit = AuditLogger(log_path=None, sink=audit_sink)
    limiter = RateLimiter(max_calls=100, window_seconds=60, backend=InMemoryBackend())
    tools = AuronTools(
        adapter, policy, audit, rate_limiter=limiter,
        confirmations=ConfirmationTokenStore(ttl_seconds=300),
        idempotency=IdempotencyStore(ttl_seconds=3600, max_entries=100),
        supported_capability_ids=supported_capability_ids,
    )
    return tools, events


def _register_names(supported, tools_instance=None):
    server = MCPServer("test")
    if supported is not None and tools_instance is None:
        tools_instance, _ = _make_tools(supported_capability_ids=None)
    registered = register_tools(server, supported_capability_ids=supported, tools_instance=tools_instance)
    return set(registered), server


# --- Finding 1 ---

async def test_discovery_unrestricted_matches_registered_tools():
    all_caps = {c.id for c in auron_beauty_capabilities()}
    tools, _events = _make_tools(supported_capability_ids=None)  # default all
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    announced = {t["capability_id"] for t in res["capabilities"]}
    assert announced == all_caps
    registered_names, _server = _register_names(None)
    announced_names = {t["tool"] for t in res["capabilities"]}
    assert announced_names == registered_names


async def test_discovery_restricted_only_announces_enabled_capabilities():
    supported = {"beauty.sales.summary.read", "beauty.platform.capabilities.read"}
    tools, _events = _make_tools(supported_capability_ids=supported)
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    announced = {t["capability_id"] for t in res["capabilities"]}
    assert announced == supported
    registered_names, _server = _register_names(supported)
    announced_names = {t["tool"] for t in res["capabilities"]}
    assert announced_names == registered_names


async def test_discovery_enabled_others_disabled():
    supported = {"beauty.platform.capabilities.read"}
    tools, _events = _make_tools(supported_capability_ids=supported)
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    assert {t["capability_id"] for t in res["capabilities"]} == {"beauty.platform.capabilities.read"}
    assert {t["tool"] for t in res["capabilities"]} == {"auron_capabilities"}


async def test_discovery_disabled_not_registered():
    supported = {"beauty.sales.summary.read"}  # no discovery
    registered_names, _server = _register_names(supported)
    assert "auron_capabilities" not in registered_names
    # discovery tool not registered, so MCP won't expose it; direct call would still be guarded by capability set
    tools, _events = _make_tools(supported_capability_ids=supported)
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    assert "beauty.platform.capabilities.read" not in {t["capability_id"] for t in res["capabilities"]}


async def test_provider_no_capabilities():
    tools, _events = _make_tools(supported_capability_ids=set())
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    assert res["capabilities"] == []
    assert res["count"] == 0


async def test_two_instances_different_capability_sets_no_contamination():
    tools_a, _ = _make_tools(supported_capability_ids={"beauty.sales.summary.read", "beauty.platform.capabilities.read"})
    tools_b, _ = _make_tools(supported_capability_ids={"beauty.appointments.today.read", "beauty.platform.capabilities.read"})
    res_a = await tools_a.capabilities(_ctx("CLIENT_ADMIN"))
    res_b = await tools_b.capabilities(_ctx("CLIENT_ADMIN"))
    assert {t["capability_id"] for t in res_a["capabilities"]} == {"beauty.sales.summary.read", "beauty.platform.capabilities.read"}
    assert {t["capability_id"] for t in res_b["capabilities"]} == {"beauty.appointments.today.read", "beauty.platform.capabilities.read"}


async def test_no_announced_tool_absent_from_effective_registration():
    supported = {"beauty.sales.summary.read", "beauty.platform.capabilities.read", "beauty.appointments.create.preview"}  # preview without write
    # registration is atomic; preview without write should be excluded
    server = MCPServer("test")
    tools, _events = _make_tools(supported_capability_ids=None)
    registered = register_tools(server, supported_capability_ids=supported, tools_instance=tools)
    registered_names = set(registered)
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    announced_names = {t["tool"] for t in res["capabilities"]}
    assert announced_names.issubset(registered_names)
    assert announced_names == registered_names
    assert "auron_create_appointment" not in announced_names
    assert "auron_preview_create_appointment" not in announced_names


async def test_register_tools_updates_tools_instance_effective_capabilities():
    supported = {"beauty.sales.summary.read", "beauty.platform.capabilities.read"}
    server = MCPServer("test")
    tools, _events = _make_tools(supported_capability_ids=None)
    registered = register_tools(server, supported_capability_ids=supported, tools_instance=tools)
    assert set(registered) == {"auron_sales_summary", "auron_capabilities"}
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    assert {t["tool"] for t in res["capabilities"]} == {"auron_sales_summary", "auron_capabilities"}


async def test_register_tools_rejects_restricted_registration_without_tools_instance():
    # Option A: fail closed/explicit to prevent server/tools discovery drift.
    supported = {"beauty.sales.summary.read"}
    server = MCPServer("test")
    with pytest.raises(ValueError, match="tools_instance is required"):
        register_tools(server, supported_capability_ids=supported)


# --- Finding 2 ---

async def test_authorized_discovery_generates_audit_record():
    tools, events = _make_tools(supported_capability_ids={"beauty.platform.capabilities.read"})
    res = await tools.capabilities(_ctx("CLIENT_ADMIN"))
    assert res["count"] == 1
    assert len(events) == 1
    assert '"tool": "capabilities.read"' in events[0]
    assert '"outcome": "success"' in events[0]


async def test_denied_discovery_generates_audit_record():
    from auron_mcp.policy import AuthorizationError
    tools, events = _make_tools(role="UNKNOWN_ROLE", supported_capability_ids={"beauty.platform.capabilities.read"})
    with pytest.raises(AuthorizationError):
        await tools.capabilities(_ctx("UNKNOWN_ROLE"))
    assert len(events) == 1
    assert '"tool": "capabilities.read"' in events[0]
    assert '"outcome": "denied"' in events[0]


async def test_capabilities_read_operation_name_in_audit():
    tools, events = _make_tools(supported_capability_ids={"beauty.platform.capabilities.read"})
    await tools.capabilities(_ctx("CLIENT_ADMIN"))
    assert any('"tool": "capabilities.read"' in e for e in events)


async def test_no_duplicate_audit_records():
    tools, events = _make_tools(supported_capability_ids={"beauty.platform.capabilities.read"})
    await tools.capabilities(_ctx("CLIENT_ADMIN"))
    assert len(events) == 1


async def test_errors_not_hidden():
    from auron_mcp.policy import AuthorizationError
    tools, events = _make_tools(role="UNKNOWN_ROLE", supported_capability_ids={"beauty.platform.capabilities.read"})
    with pytest.raises(AuthorizationError):
        await tools.capabilities(_ctx("UNKNOWN_ROLE"))
    # still audited
    assert len(events) == 1
    assert '"outcome": "denied"' in events[0]


async def test_two_independent_servers_and_tools_instances_no_cross_contamination():
    server_a = MCPServer("a")
    server_b = MCPServer("b")
    tools_a, _ = _make_tools(supported_capability_ids=None)
    tools_b, _ = _make_tools(supported_capability_ids=None)

    reg_a = set(register_tools(server_a, supported_capability_ids={"beauty.sales.summary.read", "beauty.platform.capabilities.read"}, tools_instance=tools_a))
    reg_b = set(register_tools(server_b, supported_capability_ids={"beauty.appointments.today.read", "beauty.platform.capabilities.read"}, tools_instance=tools_b))

    assert reg_a == {"auron_sales_summary", "auron_capabilities"}
    assert reg_b == {"auron_appointments_today", "auron_capabilities"}
    assert set(server_a._tool_manager._tools.keys()) == reg_a
    assert set(server_b._tool_manager._tools.keys()) == reg_b

    res_a = await tools_a.capabilities(_ctx("CLIENT_ADMIN"))
    res_b = await tools_b.capabilities(_ctx("CLIENT_ADMIN"))
    assert {t["tool"] for t in res_a["capabilities"]} == reg_a
    assert {t["tool"] for t in res_b["capabilities"]} == reg_b


def test_register_tools_unrestricted_without_tools_instance_is_allowed():
    # No restriction -> no sync risk; backward-compatible.
    server = MCPServer("test")
    registered = register_tools(server)
    assert "auron_sales_summary" in registered
    assert len(registered) == 29

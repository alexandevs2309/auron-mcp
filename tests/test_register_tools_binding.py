"""Regression tests for Codex P2: handlers must bind to the supplied AuronTools instance.

`register_tools(server, tools_instance=...)` historically registered module-level
callbacks that read the module-global `tools`. A custom server with a filtered
catalog could therefore execute against the default provider (and announce the
default discovery surface). These tests prove every registered handler is bound
to the exact `tools_instance` passed to `register_tools()`.
"""

import dis
import json

import pytest
from mcp.server import MCPServer

from auron_mcp import server
from auron_mcp.adapters.mock import MockAuronAdapter
from auron_mcp.audit import AuditLogger
from auron_mcp.config import settings
from auron_mcp.integration.tool_catalog import catalog_by_tool_name
from auron_mcp.policy import PolicyEngine
from auron_mcp.ratelimit import InMemoryBackend, RateLimiter
from auron_mcp.tools import AuronTools
from auron_mcp.writes import ConfirmationTokenStore, IdempotencyStore


class _GlobalToolsSentinel:
    """Fail loudly if any handler falls back to the module-global `tools`."""

    def __getattr__(self, name):
        raise AssertionError(f"handler used module-global tools.{name}")


class _SpyTools(AuronTools):
    """AuronTools subclass that tags results with its own identity."""

    def __init__(self, label: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.label = label
        self.calls: list[str] = []

    async def sales_summary(self, ctx):
        self.calls.append("sales.summary")
        return {**await super().sales_summary(ctx), "instance": self.label}

    async def appointments_today(self, ctx):
        self.calls.append("appointments.today")
        return {**await super().appointments_today(ctx), "instance": self.label}


def _make_spy_tools(label: str) -> tuple[_SpyTools, list[str]]:
    events: list[str] = []
    tools = _SpyTools(
        label,
        MockAuronAdapter(),
        PolicyEngine(),
        AuditLogger(log_path=None, sink=lambda line: events.append(line)),
        rate_limiter=RateLimiter(max_calls=100, window_seconds=60, backend=InMemoryBackend()),
        confirmations=ConfirmationTokenStore(ttl_seconds=300),
        idempotency=IdempotencyStore(ttl_seconds=3600, max_entries=100),
    )
    return tools, events


def _result_payload(result) -> dict:
    assert not result.is_error, result
    return json.loads(result.content[0].text)


def _code_global_names(code) -> set[str]:
    names = {
        instr.argval
        for instr in dis.get_instructions(code)
        if instr.opname == "LOAD_GLOBAL" and isinstance(instr.argval, str)
    }
    for const in code.co_consts:
        if hasattr(const, "co_code"):
            names |= _code_global_names(const)
    return names


def test_tool_specs_and_default_handlers_stay_in_sync():
    spec_names = [name for name, _ in server._TOOL_SPECS]
    assert len(spec_names) == len(set(spec_names)) == 29
    assert set(spec_names) == set(server._DEFAULT_HANDLERS)
    assert set(spec_names) == set(catalog_by_tool_name())


def test_registered_handlers_never_reference_module_global_tools():
    for name, handler in server._DEFAULT_HANDLERS.items():
        assert handler.__name__ == name
        assert "tools" not in _code_global_names(handler.__code__), name


@pytest.mark.asyncio
async def test_custom_server_handlers_use_provided_tools_instance(monkeypatch):
    supported = {"beauty.sales.summary.read", "beauty.platform.capabilities.read"}
    tools, events = _make_spy_tools("custom-A")
    custom = MCPServer("custom-A")
    monkeypatch.setattr(server, "tools", _GlobalToolsSentinel())

    registered = set(server.register_tools(custom, supported_capability_ids=supported, tools_instance=tools))
    assert registered == {"auron_sales_summary", "auron_capabilities"}
    assert set(custom._tool_manager._tools) == registered

    sales = _result_payload(await custom.call_tool("auron_sales_summary", {}))
    assert sales["instance"] == "custom-A"
    assert tools.calls == ["sales.summary"]

    caps = _result_payload(await custom.call_tool("auron_capabilities", {}))
    assert {c["capability_id"] for c in caps["capabilities"]} == supported
    assert {c["tool"] for c in caps["capabilities"]} == registered
    assert any('"tool": "sales.summary.read"' in line for line in events)


@pytest.mark.asyncio
async def test_two_custom_servers_do_not_contaminate_execution_or_discovery(monkeypatch):
    monkeypatch.setattr(server, "tools", _GlobalToolsSentinel())
    tools_a, _ = _make_spy_tools("instance-A")
    tools_b, _ = _make_spy_tools("instance-B")
    server_a = MCPServer("a")
    server_b = MCPServer("b")

    caps = "beauty.platform.capabilities.read"
    reg_a = set(server.register_tools(
        server_a,
        supported_capability_ids={"beauty.sales.summary.read", caps},
        tools_instance=tools_a,
    ))
    reg_b = set(server.register_tools(
        server_b,
        supported_capability_ids={"beauty.appointments.today.read", caps},
        tools_instance=tools_b,
    ))
    assert reg_a == {"auron_sales_summary", "auron_capabilities"}
    assert reg_b == {"auron_appointments_today", "auron_capabilities"}

    res_a = _result_payload(await server_a.call_tool("auron_sales_summary", {}))
    res_b = _result_payload(await server_b.call_tool("auron_appointments_today", {}))
    assert res_a["instance"] == "instance-A"
    assert res_b["instance"] == "instance-B"
    assert tools_a.calls == ["sales.summary"]
    assert tools_b.calls == ["appointments.today"]

    caps_a = _result_payload(await server_a.call_tool("auron_capabilities", {}))
    caps_b = _result_payload(await server_b.call_tool("auron_capabilities", {}))
    assert {c["tool"] for c in caps_a["capabilities"]} == reg_a
    assert {c["tool"] for c in caps_b["capabilities"]} == reg_b

    with pytest.raises(Exception, match="Unknown tool"):
        await server_a.call_tool("auron_appointments_today", {})
    with pytest.raises(Exception, match="Unknown tool"):
        await server_b.call_tool("auron_sales_summary", {})


@pytest.mark.asyncio
async def test_bound_preview_write_pair_uses_custom_confirmation_state(monkeypatch):
    original_read_only = settings.read_only
    object.__setattr__(settings, "read_only", False)
    try:
        await _check_bound_preview_write_pair(monkeypatch)
    finally:
        object.__setattr__(settings, "read_only", original_read_only)


async def _check_bound_preview_write_pair(monkeypatch):
    supported = {
        "beauty.appointments.create.preview",
        "beauty.appointments.create.write",
    }
    tools, _ = _make_spy_tools("instance-write")
    custom = MCPServer("custom-write")
    monkeypatch.setattr(server, "tools", _GlobalToolsSentinel())
    assert set(server.register_tools(
        custom, supported_capability_ids=supported, tools_instance=tools
    )) == {"auron_preview_create_appointment", "auron_create_appointment"}

    payload = {"client": "Ana", "stylist": "Sofia", "date_time": "2026-12-24T10:00:00"}
    preview = _result_payload(await custom.call_tool("auron_preview_create_appointment", {"payload": payload}))
    token = preview["confirmation_token"]

    created = _result_payload(await custom.call_tool("auron_create_appointment", {
        "payload": payload,
        "confirmation_token": token,
        "idempotency_key": "idem-bound-1",
    }))
    assert created["status"] == "scheduled"

    replay = _result_payload(await custom.call_tool("auron_create_appointment", {
        "payload": payload,
        "confirmation_token": token,
        "idempotency_key": "idem-bound-1",
    }))
    assert replay == created
    # The confirmation token was consumed in the custom instance's own store.
    reused = _result_payload(await custom.call_tool("auron_create_appointment", {
        "payload": payload,
        "confirmation_token": token,
        "idempotency_key": "idem-bound-2",
    }))
    assert reused["error"] == "confirmation_unknown"

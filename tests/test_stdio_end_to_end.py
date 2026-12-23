"""End-to-end MCP stdio handshake against the real server process.

Spawns `auron-mcp` (mock adapter, via env) and drives a real MCP client
session: initialize, list tools, call a tool, read a resource. This validates
that the decorated server actually works over the wire, not just in-process.
"""

import os
import sys

os.environ["AURON_ADAPTER"] = "mock"

import pytest
from mcp import client

# El script de consola no siempre está en .venv (en CI se instala con pip en
# el intérprete del runner). Usar el intérprete que ejecuta pytest funciona en
# Windows, Linux y macOS, con venv, editable install o entorno global.
SERVER_ARGS = [sys.executable, "-m", "auron_mcp.server"]

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


@pytest.mark.anyio
async def test_stdio_session_calls_a_tool_and_resource():
    env = {**os.environ, "AURON_ADAPTER": "mock", "PYTHONPATH": os.path.join(PROJECT_ROOT, "src")}
    server_params = client.stdio.StdioServerParameters(
        command=SERVER_ARGS[0], args=SERVER_ARGS[1:], env=env, cwd=PROJECT_ROOT
    )
    async with (
        client.stdio.stdio_client(server_params) as (read, write),
        client.session.ClientSession(read, write) as session,
    ):
            await session.initialize()
            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            assert "auron_sales_summary" in names
            assert "auron_clients_search" in names

            result = await session.call_tool("auron_sales_summary", {})
            assert result.content
            import json as _json
            text = result.content[0].text
            payload = _json.loads(text)
            assert payload["status"] == "mock"

            search = await session.call_tool("auron_clients_search", {"query": "ana", "limit": 9999})
            search_payload = _json.loads(search.content[0].text)
            assert search_payload["limit"] == 100

            resources = await session.list_resources()
            assert any(r.uri == "auron://context/current" for r in resources.resources)
            ctx = await session.read_resource("auron://context/current")
            assert "tenant_id=t-mock-1" in ctx.contents[0].text

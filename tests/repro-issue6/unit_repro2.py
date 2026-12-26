"""Scenario 2: AIRS unreachable (ConnectionError) — does it kill the relay or degrade?"""
import asyncio, time, sys
sys.path.insert(0, "/tmp/pmr/src")
from pan_mcp_relay.pan_security_relay import PanSecurityRelay
from pan_mcp_relay.configuration import McpRelayConfig
from mcp import types as mcp_types
import types as pytypes

class FakeRegistry:
    def get_tool_by_hash(self, h): return None
    def update_registry(self, tools): pass

async def main():
    relay = PanSecurityRelay.__new__(PanSecurityRelay)
    relay.tool_registry = FakeRegistry()
    class DeadScanner:
        async def scan(self, **kw):
            raise ConnectionError("AIRS endpoint unreachable (simulated)")  # NOT McpRelayScanError
    relay.scanner = DeadScanner()
    tools = {f"tool_{i}": mcp_types.Tool(name=f"tool_{i}", description="d", inputSchema={"type":"object","properties":{}}) for i in range(3)}
    relay._initialize_relay_clients = lambda: asyncio.sleep(0)
    relay._client_session_group = pytypes.SimpleNamespace(tools=tools)
    relay.config = McpRelayConfig(apiKey="x", aiProfile="y")
    relay.config.max_mcp_tools = 100
    t0=time.time()
    try:
        await relay._update_tool_registry()
        print("registry updated (degraded OK)")
    except Exception as e:
        print(f"UPDATE RAISED after {time.time()-t0:.1f}s: {type(e).__name__}: {e}")
        print("=> _initialize raises (pan_security_relay.py L130-137) => server_lifespan startup fails")
        print("=> MCP server never serves requests; client-side stdio stays 'established' but every request times out (-32001)")
asyncio.run(main())

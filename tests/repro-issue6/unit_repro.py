"""Unit-level repro of pan-mcp-relay#6: tool-registry startup blocks server
request serving; each new tool serializes a 30s-timeout AIRS scan."""
import asyncio, time, types, sys
sys.path.insert(0, "/tmp/pmr/src")

from pan_mcp_relay.pan_security_relay import PanSecurityRelay
from mcp import types as mcp_types
from pan_mcp_relay.configuration import McpRelayConfig

class FakeTool:
    def __init__(self, name): self.name=name
    def model_dump(self, **kw): return {"description": f"demo {self.name}", "inputSchema": {"type":"object"}}

class FakeRegistry:
    def get_tool_by_hash(self, h): return None
    def update_registry(self, tools): self._n=len(tools); print(f"registry updated with {self._n} tools")

AIRS_DELAY = 8.0   # simulated slow/unreachable AIRS (real: httpx timeout=30, retries=3)

async def main():
    relay = PanSecurityRelay.__new__(PanSecurityRelay)
    # minimal attributes for _scan_tools/_scan_tool path
    relay.tool_registry = FakeRegistry()
    class FakeScanner:
        async def scan(self, **kw):
            await asyncio.sleep(AIRS_DELAY)   # simulated AIRS endpoint latency
    relay.scanner = FakeScanner()
    # bypass real downstream connections: inject tools dict directly
    tools = {f"tool_{i}": mcp_types.Tool(name=f"tool_{i}", description=f"demo {i}", inputSchema={"type":"object","properties":{}}) for i in range(3)}

    async def fake_init_clients(): pass
    relay._initialize_relay_clients = fake_init_clients
    relay._client_session_group = types.SimpleNamespace(tools=tools)
    relay.config = McpRelayConfig(apiKey="x", aiProfile="y")
    # _validate_tool_limits needs max_mcp_tools
    relay.config.max_mcp_tools = 100

    t0=time.time()
    await relay._update_tool_registry()
    total=time.time()-t0
    print(f"startup blocked for {total:.1f}s with 3 tools (AIRS latency {AIRS_DELAY}s each, serialized)")
    print(f"projected at zm1990s scale: AIRS unreachable => each tool waits full 30s timeout => 3 tools = 90s; 10 tools = 300s")
    print(f"MCP Inspector client timeout default: 60s => 'MCP error -32001: Request timed out' on tools/list")
    print("VERDICT: _update_tool_registry runs inside server_lifespan BEFORE server accepts requests (server_lifespan -> _initialize -> _update_tool_registry, pan_security_relay.py L151-155); slow AIRS = whole request pipeline starved.")

asyncio.run(main())

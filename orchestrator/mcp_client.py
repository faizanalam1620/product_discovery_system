# orchestrator/mcp_client.py
"""MCP client for connecting to Product Agent (simplified, no external MCP library)"""
import asyncio
import json
import subprocess
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class MCPClient:
    """Client for connecting to MCP servers via stdio"""

    def __init__(self, command: str, args: list[str]):
        self.command = command
        self.args = args
        self.process: Optional[subprocess.Popen] = None

    async def connect(self):
        """Connect to MCP server"""
        self.process = subprocess.Popen(
            [self.command] + self.args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=0
        )

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a tool on MCP server"""
        if not self.process:
            raise RuntimeError("Not connected to MCP server")

        # Initialize connection
        init_request = {
            "jsonrpc": "2.0",
            "method": "initialize",
            "id": 1
        }

        init_str = json.dumps(init_request) + "\n"
        self.process.stdin.write(init_str)
        self.process.stdin.flush()

        # Read initialization response
        self.process.stdout.readline()

        # Send tool call request
        request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
            "id": 2
        }

        request_str = json.dumps(request) + "\n"
        self.process.stdin.write(request_str)
        self.process.stdin.flush()

        # Read response
        response_line = self.process.stdout.readline()
        response = json.loads(response_line)

        if "error" in response:
            raise RuntimeError(f"MCP error: {response['error']}")

        # Parse tool result
        result_text = response.get("result", {}).get("content", [{}])[0].get("text", "{}")
        return json.loads(result_text)

    async def list_tools(self) -> list:
        """List available tools"""
        if not self.process:
            raise RuntimeError("Not connected to MCP server")

        # Initialize connection
        init_request = {
            "jsonrpc": "2.0",
            "method": "initialize",
            "id": 1
        }

        init_str = json.dumps(init_request) + "\n"
        self.process.stdin.write(init_str)
        self.process.stdin.flush()

        # Read initialization response
        self.process.stdout.readline()

        # Request tool list
        request = {
            "jsonrpc": "2.0",
            "method": "tools/list",
            "id": 2
        }

        request_str = json.dumps(request) + "\n"
        self.process.stdin.write(request_str)
        self.process.stdin.flush()

        response_line = self.process.stdout.readline()
        response = json.loads(response_line)

        return response.get("result", {}).get("tools", [])

    def close(self):
        """Close connection"""
        if self.process:
            self.process.terminate()
            self.process = None


async def search_products(
    category: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    features: Optional[list[str]] = None,
    command: Optional[str] = None,
    args: Optional[list[str]] = None,
) -> Dict[str, Any]:
    """Search products via Product Agent MCP"""
    client = MCPClient(
        command or "python",
        args or ["-m", "agents.product_agent.mcp_server"],
    )
    try:
        await client.connect()

        result = await client.call_tool(
            "search_products",
            {
                "category": category,
                "min_price": min_price,
                "max_price": max_price,
                "features": features
            }
        )

        return result

    finally:
        client.close()


async def plan_and_search_products(
    user_query: str,
    product_context: Optional[Dict[str, Any]] = None,
    transcript_context: Optional[str] = None,
    max_results: int = 5,
    delegation_meta: Optional[Dict[str, Any]] = None,
    command: Optional[str] = None,
    args: Optional[list[str]] = None,
) -> Dict[str, Any]:
    """Plan and search products via Product Agent MCP using query + video context."""
    client = MCPClient(
        command or "python",
        args or ["-m", "agents.product_agent.mcp_server"],
    )
    try:
        await client.connect()
        return await client.call_tool(
            "plan_and_search_products",
            {
                "user_query": user_query,
                "product_context": product_context or {},
                "transcript_context": transcript_context or "",
                "max_results": max_results,
                "delegation_meta": delegation_meta or {},
            },
        )
    finally:
        client.close()

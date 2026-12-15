"""MCP tools. Each module registers its tools on the server; tools only call application services."""

from mcp.server.mcpserver import MCPServer

from app.mcp.tools import identity


def register_all(server: MCPServer) -> None:
    identity.register(server)

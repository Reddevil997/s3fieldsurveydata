"""MCP tools. Each module registers its tools on the server; tools only call application services."""

from mcp.server.mcpserver import MCPServer

from app.mcp.tools import documents, identity, projects, questionnaires


def register_all(server: MCPServer) -> None:
    identity.register(server)
    documents.register(server)
    projects.register(server)
    questionnaires.register(server)

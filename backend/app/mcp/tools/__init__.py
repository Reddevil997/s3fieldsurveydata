"""MCP tools. Each module registers its tools on the server; tools only call application services."""

from mcp.server.mcpserver import MCPServer

from app.mcp.tools import documents, identity, insights, locations, projects, questionnaires, surveys


def register_all(server: MCPServer) -> None:
    identity.register(server)
    documents.register(server)
    projects.register(server)
    questionnaires.register(server)
    surveys.register(server)
    locations.register(server)
    insights.register(server)

"""Connector settings (env prefix FS_MCP_). The public URL comes from FS_PUBLIC_BASE_URL."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FS_MCP_", env_file=".env", extra="ignore")

    authorization_code_ttl_seconds: int = 300
    access_token_ttl_seconds: int = 3600
    refresh_token_ttl_days: int = 30


@lru_cache
def get_mcp_settings() -> MCPSettings:
    return MCPSettings()

"""Server-side configuration. Business configuration lives here or in the database, never in clients."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FS_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:pg@localhost:5432/fieldsurvey"
    public_base_url: str = "http://localhost:8000"
    session_ttl_hours: int = 12
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    password_min_length: int = 8

    # Field operations (business configuration, served to clients via /v1/config)
    location_interval_seconds: int = 300
    live_position_refresh_seconds: int = 60
    auto_checkout_hour_local: int = 20
    timezone: str = "Asia/Kolkata"
    location_retention_days: int = 90
    trail_distance_flag_meters: int = 500
    max_upload_bytes: int = 25 * 1024 * 1024
    recording_max_upload_bytes: int = 500 * 1024 * 1024
    upload_chunk_bytes: int = 5 * 1024 * 1024
    languages: list[str] = ["te", "hi", "en"]
    # Team performance targets per surveyor (0 = no target)
    surveyor_daily_target: int = 0
    surveyor_weekly_target: int = 0

    # Object storage (MinIO / S3 compatible)
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "fieldsurvey"
    s3_region: str = "us-east-1"
    local_storage_dir: str = "/data/files"
    storage_backend: str = "local"  # "local" (default, a Docker volume) or "s3" (any S3-compatible service)
    file_url_secret: str = ""  # HMAC key for signed download links; set in production
    file_url_ttl_seconds: int = 900

    # Speech to text (pluggable; "none" leaves transcripts pending)
    stt_provider: str = "none"  # none | sarvam | google | whisper
    stt_api_key: str = ""
    stt_whisper_url: str = ""  # base URL of a self-hosted OpenAI-compatible whisper server
    stt_model: str = ""  # provider model override (e.g. saarika:v2.5, large-v3)
    stt_timeout_seconds: int = 600

    # Bootstrap superroot (used only by the `bootstrap` command)
    bootstrap_username: str = "superroot"
    bootstrap_password: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()

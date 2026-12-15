"""Procrastinate job app (runs on PostgreSQL, no Redis). Tasks are registered by modules."""

from procrastinate import App, PsycopgConnector

from app.core.config import get_settings

app = App(
    connector=PsycopgConnector(
        conninfo=get_settings().database_url.replace("postgresql+psycopg://", "postgresql://")
    ),
    import_paths=["app.jobs.tasks"],
)

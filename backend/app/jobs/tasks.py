"""Background tasks. The recordings workstream adds transcription here."""

from app.jobs.app import app  # noqa: F401


# ---- surveys-locations workstream: automatic check-out --------------------------------------
@app.periodic(cron="*/15 * * * *", periodic_id="auto_checkout")
@app.task(name="auto_checkout", queue="default")
def auto_checkout(timestamp: int) -> int:
    """Close open work days once the configured local hour has passed (runs every 15 minutes)."""
    from app.core.config import get_settings
    from app.core.db import session_factory
    from app.modules.locations.service import LocationService

    with session_factory()() as session:
        return LocationService(session, get_settings()).auto_checkout()

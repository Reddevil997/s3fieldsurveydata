"""Aggregates every v1 router. Each workstream adds exactly one include line here."""

from fastapi import APIRouter

from app.api.v1 import identity, impressions, insights, projects, questionnaires, recordings, system, uploads

api_router = APIRouter(prefix="/v1")
api_router.include_router(system.router)
api_router.include_router(identity.router)
api_router.include_router(uploads.router)
api_router.include_router(projects.router)
api_router.include_router(questionnaires.router)
api_router.include_router(insights.router)
api_router.include_router(recordings.router)
api_router.include_router(impressions.router)

from app.api.v1 import audit, dashboard, exports, locations, surveys, sync  # noqa: E402  surveys-locations

for _r in (surveys, sync, locations, dashboard, exports, audit):
    api_router.include_router(_r.router)

from app.api.v1 import settings  # noqa: E402  runtime settings

api_router.include_router(settings.router)

from app.api.v1 import team  # noqa: E402  team performance and attendance

api_router.include_router(team.router)

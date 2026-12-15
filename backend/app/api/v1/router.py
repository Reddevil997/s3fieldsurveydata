"""Aggregates every v1 router. Each workstream adds exactly one include line here."""

from fastapi import APIRouter

from app.api.v1 import identity, projects, questionnaires, system, uploads

api_router = APIRouter(prefix="/v1")
api_router.include_router(system.router)
api_router.include_router(identity.router)
api_router.include_router(uploads.router)
api_router.include_router(projects.router)
api_router.include_router(questionnaires.router)

from app.api.v1 import audit, dashboard, exports, locations, surveys, sync  # noqa: E402  surveys-locations

for _r in (surveys, sync, locations, dashboard, exports, audit):
    api_router.include_router(_r.router)

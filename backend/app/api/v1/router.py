"""Aggregates every v1 router. Each workstream adds exactly one include line here."""

from fastapi import APIRouter

from app.api.v1 import identity, system, uploads

api_router = APIRouter(prefix="/v1")
api_router.include_router(system.router)
api_router.include_router(identity.router)
api_router.include_router(uploads.router)

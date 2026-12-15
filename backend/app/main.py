from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.errors import install_error_handlers
from app.mcp.server import mount_mcp


def create_app() -> FastAPI:
    app = FastAPI(title="Field Survey API", version="1.0.0")
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.include_router(api_router)
    mount_mcp(app)
    return app


app = create_app()

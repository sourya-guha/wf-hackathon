"""FastAPI application factory.

Run: `uvicorn backend.api.app:app --host 0.0.0.0 --port 8080` (the module-level `app`).
"""

from __future__ import annotations

from fastapi import FastAPI

from backend import __version__
from backend.api.middleware import install_middleware
from backend.config import Settings, get_settings
from backend.observability import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Agent Swarm Marketplace",
        version=__version__,
        description="UC09 · dynamic agent swarms for operational-efficiency risk investigations.",
    )
    app.state.settings = settings
    install_middleware(app)

    @app.get("/health", tags=["ops"])
    def health() -> dict:
        return {
            "status": "ok",
            "version": __version__,
            "llm_provider": settings.llm_provider,
        }

    return app


app = create_app()

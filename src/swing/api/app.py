"""Local API scaffold with no database, ingestion, or calculation side effects."""

from fastapi import FastAPI

from swing.api.routes import router


def create_app() -> FastAPI:
    """Create the presentation service independently of future storage adapters."""
    app = FastAPI(
        title="Swing Trade API",
        version="0.1.0",
        description="Presentation scaffold. Health only confirms the HTTP service is running.",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.include_router(router, prefix="/api")
    return app

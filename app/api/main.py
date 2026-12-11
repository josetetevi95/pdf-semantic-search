"""ASGI entry point for the HTTP API and the built frontend."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.errors.handlers import register_exception_handlers
from app.api.routers.documents import router as documents_router
from app.api.routers.health import router as health_router
from app.api.routers.search import router as search_router
from app.api.runtime.lifespan import lifespan
from app.api.schemas import ErrorResponse


def create_app(frontend_dir: Path = Path("app/frontend/dist")) -> FastAPI:
    """Build and return the FastAPI application."""
    app = FastAPI(
        title="PDF Semantic Search",
        lifespan=lifespan,
        responses={500: {"model": ErrorResponse}},
    )
    app.include_router(health_router)
    app.include_router(search_router)
    app.include_router(documents_router)
    index = frontend_dir / "index.html"
    register_exception_handlers(app, index)
    if index.is_file():

        @app.api_route("/corpus/", methods=["GET", "HEAD"], include_in_schema=False)
        @app.api_route("/corpus", methods=["GET", "HEAD"], include_in_schema=False)
        def serve_corpus() -> FileResponse:
            """Open the corpus view on direct navigation or reload."""
            return FileResponse(index, headers={"Cache-Control": "no-cache"})

    # Mounted last, so the API routes above take priority over the static files.
    # Without a frontend build (tests, Vite dev server) the API runs on its own.
    if frontend_dir.is_dir():
        frontend = StaticFiles(directory=frontend_dir, html=True)
        app.mount("/", frontend, name="frontend")
    return app


app = create_app()

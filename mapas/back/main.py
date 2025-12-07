"""Setup app, start server."""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import api
import uvicorn
from db import db
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Lifespan context manager.
    Handles startup and shutdown logic.
    """
    db.init(settings.database_url, echo=settings.debug_sql)
    if settings.debug:
        await db.create_tables()
    yield
    if db.engine:
        await db.engine.dispose()


def create_app() -> FastAPI:
    """Create FastAPI app instance."""

    app = FastAPI(
        title="Mapas API",
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
    )

    app.include_router(api.router)

    if settings.serve_static:
        static_path = os.path.normpath(settings.serve_static)
        if os.path.exists(static_path):
            app.mount("/media/", StaticFiles(directory=static_path), name="media")

    return app


app = create_app()


def main() -> None:

    if settings.debug:
        print("settings:", settings.model_dump())

    uvicorn.run(
        "main:app",
        host=settings.listen_host,
        port=settings.listen_port,
        workers=settings.debug and 1 or settings.workers,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info",
    )


if __name__ == "__main__":
    main()

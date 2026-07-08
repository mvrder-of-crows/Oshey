"""FastAPI app factory and entrypoint."""

from __future__ import annotations

from fastapi import FastAPI, status
from fastapi.responses import JSONResponse

from oshey.config import get_settings
from oshey.db import check_db_connection


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Oshey", version=settings.app_version)

    @app.get("/health")
    def health() -> JSONResponse:
        db_ok = check_db_connection()
        body = {
            "status": "ok" if db_ok else "degraded",
            "version": settings.app_version,
            "environment": settings.environment,
            "db_connected": db_ok,
        }
        code = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(content=body, status_code=code)

    return app


app = create_app()

"""FastAPI app factory and entrypoint."""

from __future__ import annotations

from fastapi import FastAPI, status
from fastapi.responses import JSONResponse

from oshey.config import get_settings
from oshey.db import check_db_connection, init_db
from oshey.routes import rail_health, transactions


def create_app() -> FastAPI:
    settings = get_settings()
    init_db()
    app = FastAPI(title="Oshey", version=settings.app_version)
    app.include_router(transactions.router)
    app.include_router(rail_health.router)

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

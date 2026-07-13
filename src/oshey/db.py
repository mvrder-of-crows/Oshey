"""SQLAlchemy engine/session setup.

Engine is built lazily from get_settings() so tests can override
DATABASE_URL (via env var or monkeypatching get_settings) before the
engine is first created.
"""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from oshey.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models — import from here, never redefine."""


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    connect_args = {"check_same_thread": False} if settings.is_sqlite else {}
    return create_engine(settings.database_url, connect_args=connect_args)


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: yields a request-scoped DB session."""
    db = get_sessionmaker()()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> bool:
    """Lightweight liveness check — used by /health. Returns True if the DB answers a trivial query."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def init_db() -> None:
    """Create all tables that don't already exist. Called once at app
    startup (see main.create_app()). create_all() is idempotent, so this
    is safe to call repeatedly.

    No migration tool (e.g. Alembic) is wired in yet -- acceptable while
    environment=="private" only ever targets a disposable sqlite file with
    no data worth preserving (see config.py). A real migration story is
    needed before beta/public ever runs against a persistent Postgres
    database with real data in it.
    """
    Base.metadata.create_all(get_engine())

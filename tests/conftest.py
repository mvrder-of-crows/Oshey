"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from oshey import models  # noqa: F401 -- registers models onto Base.metadata
from oshey.db import Base, get_db


@pytest.fixture()
def db_session():
    """A fresh in-memory sqlite session per test -- isolated from the app's
    real (file-backed) engine in oshey.db, so tests never touch oshey_dev.db.

    StaticPool is required here: FastAPI's TestClient runs each request in
    a worker thread (via anyio's run_in_threadpool), and SQLAlchemy's
    default pooling for sqlite ":memory:" hands each distinct thread its
    own separate, empty in-memory database -- StaticPool forces every
    checkout (any thread) onto the single underlying connection instead,
    so the `client` fixture below sees the same schema/data this fixture
    sets up.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session):
    """A TestClient wired to the same in-memory db_session as the fixture
    above (via FastAPI's dependency_overrides), so route-level tests and
    direct db_session assertions in the same test see the same data.
    """
    from oshey.main import create_app

    # create_app() calls init_db() against the default (file-backed)
    # engine as a side effect -- idempotent create_all(), harmless, but
    # means the real oshey_dev.db picks up schema even from test runs.
    # Acceptable for now (sqlite dev file, no real data); revisit if a
    # cleaner test-only app factory becomes worth building.
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    return TestClient(app)


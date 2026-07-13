"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from oshey import models  # noqa: F401 -- registers models onto Base.metadata
from oshey.db import Base


@pytest.fixture()
def db_session():
    """A fresh in-memory sqlite session per test -- isolated from the app's
    real (file-backed) engine in oshey.db, so tests never touch oshey_dev.db.
    """
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()

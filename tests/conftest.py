"""Shared pytest fixtures for database-backed tests."""

from __future__ import annotations

# Ensure all models are registered on Base.metadata
import app.models  # noqa: F401
import pytest
from app.database.base import Base
from app.database.session import SessionLocal, engine
from sqlalchemy import text
from sqlalchemy.orm import Session


@pytest.fixture(scope="session", autouse=True)
def create_schema() -> None:
    """Create/upgrade tables for integration tests if migrations were not applied yet."""
    Base.metadata.create_all(bind=engine)
    # Stage 6 adds embedding JSONB; create_all does not ALTER existing tables.
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE document_chunks "
                "ADD COLUMN IF NOT EXISTS embedding JSONB"
            )
        )


@pytest.fixture()
def db_session() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()

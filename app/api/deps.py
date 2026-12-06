"""Shared FastAPI dependencies for versioned routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.tools.portfolio import DEFAULT_PROJECT_ID, project_in_db

DbSession = Annotated[Session, Depends(get_db)]


def project_session(session: Session, project_id: str) -> Session | None:
    """Return ``session`` when the project is loaded in PostgreSQL, else ``None``.

    ``None`` selects the synthetic Acme file path (only valid for ``PROJ-ACME-001``).
    Raises 404 for any other project that is not in the database.
    """
    if project_in_db(session, project_id):
        return session
    if project_id == DEFAULT_PROJECT_ID:
        return None
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Project not found: {project_id}",
    )

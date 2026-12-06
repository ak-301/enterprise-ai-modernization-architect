"""Audit trail route (Stage 12 governance)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession
from app.auth import Principal, list_audit_events, require_permission
from app.models.enums import AuditAction
from app.schemas.analysis import AuditEventRead

router = APIRouter(tags=["audit"])

AuditPrincipal = Annotated[Principal, Depends(require_permission("audit_read"))]


@router.get("/audit", response_model=list[AuditEventRead])
def list_audit(
    db: DbSession,
    _principal: AuditPrincipal,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    entity_id: str | None = None,
    action: AuditAction | None = None,
) -> list[AuditEventRead]:
    """Newest-first audit events (analyst / architect)."""
    events = list_audit_events(db, limit=limit, entity_id=entity_id, action=action)
    return [AuditEventRead.model_validate(e) for e in events]

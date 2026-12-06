"""Recommendation + approval routes (Stage 11 agent, Stage 12 simulated auth)."""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Body, Depends, HTTPException, status

from app.agents.models import ApplicationNotFoundError
from app.agents.pipeline import persist_recommendation, run_architect_for_app
from app.api.deps import DbSession, project_session
from app.auth import (
    InvalidTransitionError,
    PermissionDeniedError,
    Principal,
    RecommendationNotFoundError,
    approve_recommendation,
    reject_recommendation,
    require_permission,
)
from app.schemas.analysis import ApprovalRead, MigrationRecommendationRead
from app.schemas.api import (
    DecisionRequest,
    DecisionResponse,
    RecommendRequest,
    RecommendResponse,
)

router = APIRouter(tags=["recommendations"])

RecommendPrincipal = Annotated[Principal, Depends(require_permission("recommend"))]
ApprovePrincipal = Annotated[Principal, Depends(require_permission("approve"))]
RejectPrincipal = Annotated[Principal, Depends(require_permission("reject"))]


def _request_id() -> str | None:
    value = structlog.contextvars.get_contextvars().get("request_id")
    return str(value) if value else None


@router.post("/applications/{application_id}/recommend", response_model=RecommendResponse)
def recommend_application(
    application_id: str,
    db: DbSession,
    principal: RecommendPrincipal,
    body: Annotated[RecommendRequest | None, Body()] = None,
) -> RecommendResponse:
    """Run the architect agent (stub synthesizer); persists when the project is in the DB."""
    request = body or RecommendRequest()
    session = project_session(db, request.project_id)
    try:
        result = run_architect_for_app(
            application_id,
            session=session,
            project_id=request.project_id,
            query=request.query,
        )
    except ApplicationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    persisted = False
    if request.persist and session is not None:
        try:
            persist_recommendation(
                session, result, actor=principal.actor, request_id=_request_id()
            )
            session.commit()
        except Exception:
            session.rollback()
            raise
        persisted = True
    return RecommendResponse(recommendation=result, persisted=persisted)


def _decide(
    db: DbSession,
    external_id: str,
    body: DecisionRequest | None,
    principal: Principal,
    *,
    approve: bool,
) -> DecisionResponse:
    decide = approve_recommendation if approve else reject_recommendation
    try:
        rec, approval = decide(
            db,
            external_id,
            role=principal.role,
            actor=principal.actor,
            reason=body.reason if body else None,
            request_id=_request_id(),
        )
        db.commit()
    except PermissionDeniedError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except RecommendationNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidTransitionError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    db.refresh(rec)
    db.refresh(approval)
    return DecisionResponse(
        recommendation=MigrationRecommendationRead.model_validate(rec),
        approval=ApprovalRead.model_validate(approval),
    )


@router.post("/recommendations/{external_id}/approve", response_model=DecisionResponse)
def approve(
    external_id: str,
    db: DbSession,
    principal: ApprovePrincipal,
    body: Annotated[DecisionRequest | None, Body()] = None,
) -> DecisionResponse:
    """Approve a recommendation (architect only)."""
    return _decide(db, external_id, body, principal, approve=True)


@router.post("/recommendations/{external_id}/reject", response_model=DecisionResponse)
def reject(
    external_id: str,
    db: DbSession,
    principal: RejectPrincipal,
    body: Annotated[DecisionRequest | None, Body()] = None,
) -> DecisionResponse:
    """Reject a recommendation (architect only)."""
    return _decide(db, external_id, body, principal, approve=False)

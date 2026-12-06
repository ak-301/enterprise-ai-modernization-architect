"""Approval workflow + audit trail (SIMULATED governance; see ``app.auth.roles``)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.policy import load_policy
from app.auth.roles import PermissionDeniedError, Role, check_permission
from app.models import Application, Approval, AuditEvent, MigrationRecommendation
from app.models.enums import ApprovalDecision, AuditAction, RecommendationStatus


class RecommendationNotFoundError(LookupError):
    """No recommendation exists for the supplied external id."""


class InvalidTransitionError(ValueError):
    """Recommendation is not in a state that allows the requested decision."""


def record_audit_event(
    session: Session,
    *,
    action: AuditAction,
    actor: str,
    project_id: Any = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    message: str | None = None,
    details: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> AuditEvent:
    event = AuditEvent(
        project_id=project_id,
        action=action,
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        request_id=request_id,
        message=message,
        details_json=details,
    )
    session.add(event)
    session.flush()
    return event


def get_recommendation(session: Session, external_id: str) -> MigrationRecommendation:
    rec = session.scalars(
        select(MigrationRecommendation)
        .where(MigrationRecommendation.external_id == external_id)
        .order_by(MigrationRecommendation.created_at.desc())
    ).first()
    if rec is None:
        raise RecommendationNotFoundError(f"Recommendation not found: {external_id}")
    return rec


def _decide(
    session: Session,
    external_id: str,
    *,
    decision: ApprovalDecision,
    role: Role,
    actor: str,
    reason: str | None,
    request_id: str | None,
) -> tuple[MigrationRecommendation, Approval]:
    action = "approve" if decision == ApprovalDecision.APPROVED else "reject"
    check_permission(role, action)

    rec = get_recommendation(session, external_id)
    if rec.status not in load_policy().decidable_statuses:
        raise InvalidTransitionError(
            f"Recommendation {external_id} is {rec.status.value}; cannot {action}"
        )

    original = rec.status
    rec.status = (
        RecommendationStatus.APPROVED
        if decision == ApprovalDecision.APPROVED
        else RecommendationStatus.REJECTED
    )
    approval = Approval(
        recommendation_id=rec.id,
        decision=decision,
        decided_by=actor,
        decided_at=datetime.now(UTC),
        reason=reason,
        original_strategy=rec.strategy.value,
        modified_strategy=None,
        evidence_ids=list(rec.evidence_ids) if rec.evidence_ids else None,
    )
    session.add(approval)

    application = session.get(Application, rec.application_id)
    record_audit_event(
        session,
        action=AuditAction.APPROVE if action == "approve" else AuditAction.REJECT,
        actor=actor,
        project_id=application.project_id if application else None,
        entity_type="migration_recommendation",
        entity_id=rec.external_id,
        request_id=request_id,
        message=f"Recommendation {rec.external_id} {rec.status.value} by {role.value}",
        details={
            "role": role.value,
            "previous_status": original.value,
            "new_status": rec.status.value,
            "strategy": rec.strategy.value,
            "reason": reason,
        },
    )
    session.flush()
    return rec, approval


def approve_recommendation(
    session: Session,
    external_id: str,
    *,
    role: Role,
    actor: str,
    reason: str | None = None,
    request_id: str | None = None,
) -> tuple[MigrationRecommendation, Approval]:
    """Approve a draft/pending recommendation (architect only)."""
    return _decide(
        session,
        external_id,
        decision=ApprovalDecision.APPROVED,
        role=role,
        actor=actor,
        reason=reason,
        request_id=request_id,
    )


def reject_recommendation(
    session: Session,
    external_id: str,
    *,
    role: Role,
    actor: str,
    reason: str | None = None,
    request_id: str | None = None,
) -> tuple[MigrationRecommendation, Approval]:
    """Reject a draft/pending recommendation (architect only)."""
    return _decide(
        session,
        external_id,
        decision=ApprovalDecision.REJECTED,
        role=role,
        actor=actor,
        reason=reason,
        request_id=request_id,
    )


def list_audit_events(
    session: Session,
    *,
    limit: int = 100,
    entity_id: str | None = None,
    action: AuditAction | None = None,
) -> list[AuditEvent]:
    """Newest-first audit events."""
    stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id)
    if entity_id:
        stmt = stmt.where(AuditEvent.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    return list(session.scalars(stmt.limit(limit)).all())


__all__ = [
    "InvalidTransitionError",
    "PermissionDeniedError",
    "RecommendationNotFoundError",
    "approve_recommendation",
    "get_recommendation",
    "list_audit_events",
    "record_audit_event",
    "reject_recommendation",
]

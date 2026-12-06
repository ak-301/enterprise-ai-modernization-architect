"""Stage 11 orchestration: run the architect agent and persist its recommendation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.agents.graph import ArchitectGraph
from app.agents.models import AgentState, ApplicationNotFoundError, RecommendationResult
from app.auth.policy import apply_recommendation_policy
from app.auth.service import record_audit_event
from app.models import Application, MigrationRecommendation, Project
from app.models.enums import AuditAction, RecommendationStatus
from app.synthetic.acme import REPO_ROOT
from app.tools.portfolio import DEFAULT_PROJECT_ID

PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "acme"
AGENT_ACTOR = "agent:stub-architect"
_DECIDED = (
    RecommendationStatus.APPROVED,
    RecommendationStatus.REJECTED,
    RecommendationStatus.MODIFIED,
)


def default_report_path(application_id: str) -> Path:
    return PROCESSED_DIR / f"architect_recommendation_{application_id}.json"


def run_agent(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
    query: str | None = None,
) -> AgentState:
    """Run the state machine and return the full final state (including trace)."""
    state = AgentState(
        application_id=application_id,
        project_id=project_id,
        session=session,
        query=query,
    )
    return ArchitectGraph().run(state)


def run_architect_for_app(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
    query: str | None = None,
) -> RecommendationResult:
    """Produce a recommendation for one application (Acme files unless ``session`` given)."""
    state = run_agent(application_id, session=session, project_id=project_id, query=query)
    if state.error or state.result is None:
        raise ApplicationNotFoundError(state.error or "Agent produced no recommendation")
    return state.result


def _jsonable(value: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(json.dumps(value, default=str))
    return result


def _existing_recommendations(
    session: Session,
    application: Application,
    base_id: str,
) -> list[MigrationRecommendation]:
    return list(
        session.scalars(
            select(MigrationRecommendation)
            .where(MigrationRecommendation.application_id == application.id)
            .where(
                or_(
                    MigrationRecommendation.external_id == base_id,
                    MigrationRecommendation.external_id.like(f"{base_id}-%"),
                )
            )
            .order_by(MigrationRecommendation.created_at.desc())
        ).all()
    )


def persist_recommendation(
    session: Session,
    result: RecommendationResult,
    *,
    actor: str = AGENT_ACTOR,
    request_id: str | None = None,
) -> MigrationRecommendation:
    """Upsert the recommendation row and write a RECOMMEND audit event.

    Re-running for an application updates its open (draft / pending) recommendation in
    place; if every earlier one was decided, a new ``REC-<app>-<n>`` row is created.
    ``result.external_id`` is updated to the stored value. Caller commits.
    """
    application = session.scalar(
        select(Application)
        .join(Project, Project.id == Application.project_id)
        .where(Project.external_id == result.project_external_id)
        .where(Application.external_id == result.application_id)
    )
    if application is None:
        raise ApplicationNotFoundError(
            f"Application {result.application_id} not in project {result.project_external_id}"
        )

    base_id = result.external_id
    existing = _existing_recommendations(session, application, base_id)
    rec = next((r for r in existing if r.status not in _DECIDED), None)
    if rec is not None:
        result.external_id = rec.external_id
    elif existing:
        result.external_id = f"{base_id}-{len(existing) + 1}"

    status = apply_recommendation_policy(
        RecommendationStatus.DRAFT, criticality=application.criticality.value
    )
    details = _jsonable({**result.details, "trace": [t.model_dump() for t in result.trace]})
    values: dict[str, Any] = {
        "strategy": result.strategy,
        "confidence": result.confidence,
        "reasoning": result.reasoning,
        "assumptions": result.assumptions,
        "risks_summary": result.risks_summary,
        "alternatives": list(result.alternatives) or None,
        "evidence_ids": list(result.evidence_ids) or None,
        "status": status,
        "details_json": details,
    }
    if rec is None:
        rec = MigrationRecommendation(
            application_id=application.id, external_id=result.external_id, **values
        )
        session.add(rec)
    else:
        for key, value in values.items():
            setattr(rec, key, value)
    result.status = status
    session.flush()

    record_audit_event(
        session,
        action=AuditAction.RECOMMEND,
        actor=actor,
        project_id=application.project_id,
        entity_type="migration_recommendation",
        entity_id=rec.external_id,
        request_id=request_id,
        message=f"Recommendation {rec.external_id} generated ({rec.strategy.value})",
        details={
            "application_id": result.application_id,
            "status": status.value,
            "synthesizer": result.synthesizer,
            "evidence_ids": list(result.evidence_ids),
        },
    )
    return rec


def write_recommendation_report(result: RecommendationResult, path: Path | None = None) -> Path:
    target = path or default_report_path(result.application_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return target


def recommendation_summary(result: RecommendationResult) -> dict[str, Any]:
    return {
        "external_id": result.external_id,
        "application_id": result.application_id,
        "project_external_id": result.project_external_id,
        "criticality": result.criticality,
        "strategy": result.strategy.value,
        "confidence": result.confidence,
        "status": result.status.value,
        "alternatives": result.alternatives,
        "evidence_ids": result.evidence_ids,
        "insufficient_evidence": result.insufficient_evidence,
        "citation_check": result.citation_check.model_dump(),
        "steps": [t.step for t in result.trace],
        "source": result.source,
    }

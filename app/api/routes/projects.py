"""Project inventory + engine report routes (Stage 13).

Engines run on demand. If the project is loaded in PostgreSQL the DB path is used;
otherwise ``PROJ-ACME-001`` falls back to the synthetic Acme files.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DbSession, project_session
from app.models import Application, Project
from app.schemas.api import ApplicationSummary, ProjectSummary
from app.tools.portfolio import (
    DEFAULT_PROJECT_ID,
    acme_portfolio,
    load_analysis,
    load_cost_report,
    load_risk_report,
    load_wave_plan,
)

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=list[ProjectSummary])
def list_projects(db: DbSession) -> list[ProjectSummary]:
    """List DB projects, plus the synthetic Acme file project when not yet loaded."""
    rows = db.scalars(select(Project).order_by(Project.external_id)).all()
    projects = [
        ProjectSummary(
            external_id=p.external_id,
            name=p.name,
            organization_name=p.organization_name,
            description=p.description,
            industry=p.industry,
            source="database",
        )
        for p in rows
    ]
    if not any(p.external_id == DEFAULT_PROJECT_ID for p in projects):
        meta = acme_portfolio()["project"]
        projects.append(
            ProjectSummary(
                external_id=str(meta["external_id"]),
                name=str(meta["name"]),
                organization_name=str(meta["organization_name"]),
                description=meta.get("description"),
                industry=meta.get("industry"),
                source="acme_file",
            )
        )
    return projects


@router.get("/projects/{project_id}/applications", response_model=list[ApplicationSummary])
def list_project_applications(project_id: str, db: DbSession) -> list[ApplicationSummary]:
    session = project_session(db, project_id)
    if session is None:
        return [
            ApplicationSummary(
                application_id=str(a["application_id"]),
                name=str(a.get("application_name") or ""),
                owner=a.get("owner"),
                business_unit=a.get("business_unit"),
                technology=a.get("technology"),
                version=a.get("version"),
                criticality=str(a.get("criticality") or "medium"),
                environment=a.get("environment"),
                deployment_model=a.get("deployment_model"),
                age_years=a.get("age_years"),
                is_active=bool(a.get("is_active", True)),
            )
            for a in acme_portfolio()["applications"]
        ]
    apps = session.scalars(
        select(Application)
        .join(Project, Project.id == Application.project_id)
        .where(Project.external_id == project_id)
        .order_by(Application.external_id)
    ).all()
    return [
        ApplicationSummary(
            application_id=a.external_id,
            name=a.name,
            owner=a.owner,
            business_unit=a.business_unit,
            technology=a.technology,
            version=a.version,
            criticality=a.criticality.value,
            environment=a.environment.value,
            deployment_model=a.deployment_model.value,
            age_years=a.age_years,
            is_active=a.is_active,
        )
        for a in apps
    ]


@router.get("/projects/{project_id}/analysis")
def project_analysis(project_id: str, db: DbSession) -> dict[str, Any]:
    """Stage 7 modernization analysis."""
    session = project_session(db, project_id)
    return load_analysis(session, project_id).to_dict()


@router.get("/projects/{project_id}/risk")
def project_risk(project_id: str, db: DbSession) -> dict[str, Any]:
    """Stage 8 risk report."""
    session = project_session(db, project_id)
    return load_risk_report(session, project_id).to_dict()


@router.get("/projects/{project_id}/cost")
def project_cost(project_id: str, db: DbSession) -> dict[str, Any]:
    """Stage 9 ASSUMED cost report."""
    session = project_session(db, project_id)
    return load_cost_report(session, project_id).to_dict()


@router.get("/projects/{project_id}/waves")
def project_waves(project_id: str, db: DbSession) -> dict[str, Any]:
    """Stage 10 migration wave plan."""
    session = project_session(db, project_id)
    return load_wave_plan(session, project_id).to_dict()


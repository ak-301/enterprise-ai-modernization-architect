"""Portfolio loaders shared by agent tools and API routes.

Default path is the synthetic Acme files (no database). When a SQLAlchemy session is
supplied the same engines run against the persisted project instead. Acme results are
deterministic, so they are cached per process.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.models import PortfolioAnalysis
from app.analysis.pipeline import analyze_acme_portfolio, analyze_project_from_db
from app.cost.models import PortfolioCostReport
from app.cost.pipeline import estimate_acme_costs, estimate_project_costs_from_db
from app.graph.builder import (
    build_acme_graph,
    load_clean_acme_portfolio,
    load_project_graph_from_db,
)
from app.graph.models import GraphAnalysis, GraphEdge
from app.graph.pipeline import analyze_acme_graph, analyze_project_graph
from app.migration.models import PortfolioWavePlan
from app.migration.pipeline import plan_acme_waves, plan_project_waves_from_db
from app.models import Project
from app.risk.models import PortfolioRiskReport
from app.risk.pipeline import assess_acme_risks, assess_project_risks_from_db

DEFAULT_PROJECT_ID = "PROJ-ACME-001"
SOURCE_FILE = "acme_file"
SOURCE_DB = "database"


class ProjectNotFoundError(ValueError):
    """Raised when a project is unavailable from files or the database."""


def source_label(session: Session | None) -> str:
    return SOURCE_DB if session is not None else SOURCE_FILE


def project_in_db(session: Session, project_id: str) -> bool:
    return (
        session.scalar(select(Project.id).where(Project.external_id == project_id)) is not None
    )


def _require_file_project(session: Session | None, project_id: str) -> None:
    if session is None and project_id != DEFAULT_PROJECT_ID:
        raise ProjectNotFoundError(
            f"Project {project_id!r} is not available from Acme files; supply a DB session"
        )


@lru_cache(maxsize=1)
def _acme_portfolio() -> dict[str, Any]:
    return load_clean_acme_portfolio()


@lru_cache(maxsize=1)
def _acme_graph_inputs() -> tuple[Any, list[Any], list[GraphEdge], str]:
    return build_acme_graph()


@lru_cache(maxsize=1)
def _acme_graph_analysis() -> GraphAnalysis:
    return analyze_acme_graph(write_report=False)


@lru_cache(maxsize=1)
def _acme_analysis() -> PortfolioAnalysis:
    return analyze_acme_portfolio()


@lru_cache(maxsize=1)
def _acme_risk() -> PortfolioRiskReport:
    return assess_acme_risks()


@lru_cache(maxsize=1)
def _acme_cost() -> PortfolioCostReport:
    return estimate_acme_costs()


@lru_cache(maxsize=1)
def _acme_waves() -> PortfolioWavePlan:
    return plan_acme_waves()


def acme_portfolio() -> dict[str, Any]:
    """Cleaned synthetic Acme portfolio (Stage 4 transforms, no DB)."""
    return _acme_portfolio()


def load_graph_edges(
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> list[GraphEdge]:
    _require_file_project(session, project_id)
    if session is None:
        return list(_acme_graph_inputs()[2])
    _graph, _nodes, edges = load_project_graph_from_db(session, project_id)
    return edges


def load_graph_analysis(
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> GraphAnalysis:
    _require_file_project(session, project_id)
    if session is None:
        return _acme_graph_analysis()
    return analyze_project_graph(session, project_id)


def load_analysis(
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> PortfolioAnalysis:
    _require_file_project(session, project_id)
    if session is None:
        return _acme_analysis()
    return analyze_project_from_db(session, project_id)


def load_risk_report(
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> PortfolioRiskReport:
    _require_file_project(session, project_id)
    if session is None:
        return _acme_risk()
    return assess_project_risks_from_db(session, project_id)


def load_cost_report(
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> PortfolioCostReport:
    _require_file_project(session, project_id)
    if session is None:
        return _acme_cost()
    return estimate_project_costs_from_db(session, project_id)


def load_wave_plan(
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> PortfolioWavePlan:
    _require_file_project(session, project_id)
    if session is None:
        return _acme_waves()
    return plan_project_waves_from_db(session, project_id)

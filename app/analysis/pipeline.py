"""Orchestrate Stage 7 modernization analysis over Acme (or DB) inventory."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.factors import FACTOR_WEIGHTS, compute_factor_scores, weighted_modernization_score
from app.analysis.models import ApplicationAssessment, PortfolioAnalysis
from app.analysis.strategies import propose_strategies
from app.graph.builder import build_acme_graph, load_project_graph_from_db
from app.ingestion.dedupe import dedupe_applications
from app.ingestion.enrich import enrich_applications, enrich_dependencies, filter_storeable
from app.ingestion.normalize import normalize_portfolio
from app.ingestion.parse import parse_acme_raw
from app.models import Application, Project
from app.synthetic.acme import REPO_ROOT, load_technology_catalog

PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "acme"
DEFAULT_ANALYSIS_PATH = PROCESSED_DIR / "modernization_analysis.json"


def _clean_portfolio() -> dict[str, Any]:
    raw = parse_acme_raw()
    normalized = normalize_portfolio(raw)
    kept, rejected, _ = dedupe_applications(normalized["applications"])
    normalized["applications"] = enrich_applications(kept)
    normalized["dependencies"] = enrich_dependencies(normalized["dependencies"])
    return filter_storeable(normalized, rejected_application_ids=set(rejected))


def _counts(portfolio: dict[str, Any]) -> dict[str, dict[str, int]]:
    services: dict[str, int] = defaultdict(int)
    databases: dict[str, int] = defaultdict(int)
    apis: dict[str, int] = defaultdict(int)
    for row in portfolio["services"]:
        services[str(row["application_id"])] += 1
    for row in portfolio["databases"]:
        app_id = row.get("application_id")
        if app_id:
            databases[str(app_id)] += 1
    for row in portfolio["apis"]:
        apis[str(row["application_id"])] += 1
    return {"services": services, "databases": databases, "apis": apis}


def _degree_maps(graph: Any) -> tuple[dict[str, int], dict[str, int]]:
    in_deg: dict[str, int] = {}
    out_deg: dict[str, int] = {}
    for node in graph.nodes:
        key = str(node)
        if not key.startswith("application:"):
            continue
        app_id = key.split(":", 1)[1]
        in_deg[app_id] = int(graph.in_degree(node))
        out_deg[app_id] = int(graph.out_degree(node))
    return in_deg, out_deg


def assess_application(
    app: dict[str, Any],
    *,
    service_count: int = 0,
    database_count: int = 0,
    api_count: int = 0,
    in_degree: int = 0,
    out_degree: int = 0,
    catalog: dict[str, Any] | None = None,
) -> ApplicationAssessment:
    factors = compute_factor_scores(
        app,
        service_count=service_count,
        database_count=database_count,
        api_count=api_count,
        in_degree=in_degree,
        out_degree=out_degree,
        catalog=catalog,
    )
    score = weighted_modernization_score(factors)
    candidates = propose_strategies(
        app,
        modernization_score=score,
        factors=factors,
        in_degree=in_degree,
    )
    return ApplicationAssessment(
        application_id=str(app["application_id"]),
        name=str(app.get("application_name") or app.get("name") or ""),
        criticality=str(app.get("criticality") or "medium"),
        technology=app.get("technology"),
        modernization_score=score,
        factors=factors,
        primary_strategy=candidates[0] if candidates else None,
        candidates=candidates,
    )


def analyze_acme_portfolio() -> PortfolioAnalysis:
    """Analyze cleaned synthetic Acme applications (no DB required)."""
    portfolio = _clean_portfolio()
    catalog = load_technology_catalog()
    counts = _counts(portfolio)
    graph, _nodes, _edges, project_id = build_acme_graph()
    in_deg, out_deg = _degree_maps(graph)

    assessments: list[ApplicationAssessment] = []
    for app in portfolio["applications"]:
        app_id = str(app["application_id"])
        assessments.append(
            assess_application(
                app,
                service_count=counts["services"].get(app_id, 0),
                database_count=counts["databases"].get(app_id, 0),
                api_count=counts["apis"].get(app_id, 0),
                in_degree=in_deg.get(app_id, 0),
                out_degree=out_deg.get(app_id, 0),
                catalog=catalog,
            )
        )
    return PortfolioAnalysis(
        project_external_id=project_id,
        assessments=assessments,
        weights=dict(FACTOR_WEIGHTS),
    )


def analyze_project_from_db(
    session: Session,
    project_external_id: str = "PROJ-ACME-001",
) -> PortfolioAnalysis:
    """Analyze applications persisted for a project (Stage 4 load)."""
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is None:
        raise ValueError(f"Project not found: {project_external_id}")

    catalog = load_technology_catalog()
    graph, _nodes, _edges = load_project_graph_from_db(session, project_external_id)
    in_deg, out_deg = _degree_maps(graph)

    apps = session.scalars(
        select(Application).where(Application.project_id == project.id)
    ).all()
    assessments: list[ApplicationAssessment] = []
    for app in apps:
        # Approximate complexity from relationships already loaded / lazy
        service_count = len(app.services) if app.services is not None else 0
        database_count = len(app.databases) if app.databases is not None else 0
        api_count = len(app.apis) if app.apis is not None else 0
        row = {
            "application_id": app.external_id,
            "application_name": app.name,
            "owner": app.owner,
            "technology": app.technology,
            "version": app.version,
            "criticality": app.criticality.value,
            "deployment_model": app.deployment_model.value,
            "age_years": app.age_years,
            "notes": app.description,
            "is_active": app.is_active,
        }
        assessments.append(
            assess_application(
                row,
                service_count=service_count,
                database_count=database_count,
                api_count=api_count,
                in_degree=in_deg.get(app.external_id, 0),
                out_degree=out_deg.get(app.external_id, 0),
                catalog=catalog,
            )
        )
    return PortfolioAnalysis(
        project_external_id=project_external_id,
        assessments=assessments,
        weights=dict(FACTOR_WEIGHTS),
    )


def write_analysis_report(
    analysis: PortfolioAnalysis,
    path: Path = DEFAULT_ANALYSIS_PATH,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(analysis.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path


def analysis_summary(analysis: PortfolioAnalysis) -> dict[str, Any]:
    payload = analysis.to_dict()
    return {
        "project_external_id": payload["project_external_id"],
        "application_count": payload["application_count"],
        "weights": payload["weights"],
        "top_by_score": payload["top_by_score"],
        "strategy_counts": _strategy_counts(analysis),
    }


def _strategy_counts(analysis: PortfolioAnalysis) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for a in analysis.assessments:
        if a.primary_strategy:
            counts[a.primary_strategy.strategy.value] += 1
    return dict(sorted(counts.items()))

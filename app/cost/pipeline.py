"""Stage 9 orchestration: estimate portfolio costs from Acme inventory or DB."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.analysis.factors import catalog_status_for_tech
from app.analysis.pipeline import assess_application
from app.cost.estimate import estimate_application_cost
from app.cost.models import ApplicationCostEstimate, PortfolioCostReport
from app.cost.rates import COST_DISCLAIMER
from app.graph.builder import build_acme_graph, load_project_graph_from_db
from app.ingestion.dedupe import dedupe_applications
from app.ingestion.enrich import enrich_applications, enrich_dependencies, filter_storeable
from app.ingestion.normalize import normalize_portfolio
from app.ingestion.parse import parse_acme_raw
from app.models import Application, CostEstimate, Project
from app.models.enums import ModernizationStrategy
from app.synthetic.acme import REPO_ROOT, load_technology_catalog

PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "acme"
DEFAULT_COST_REPORT_PATH = PROCESSED_DIR / "cost_report.json"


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


def _sensitive_db_apps(portfolio: dict[str, Any]) -> set[str]:
    sensitive: set[str] = set()
    for row in portfolio["databases"]:
        flag = row.get("contains_sensitive_data")
        if flag is True or str(flag).lower() in {"true", "1", "yes"}:
            app_id = row.get("application_id")
            if app_id:
                sensitive.add(str(app_id))
    return sensitive


def _strategy_for(
    app: dict[str, Any],
    *,
    service_count: int,
    database_count: int,
    api_count: int,
    in_degree: int,
    out_degree: int,
    catalog: dict[str, Any],
) -> tuple[str, str | None]:
    assessment = assess_application(
        app,
        service_count=service_count,
        database_count=database_count,
        api_count=api_count,
        in_degree=in_degree,
        out_degree=out_degree,
        catalog=catalog,
    )
    strategy = (
        assessment.primary_strategy.strategy.value
        if assessment.primary_strategy
        else ModernizationStrategy.REHOST.value
    )
    status = catalog_status_for_tech(
        app.get("technology"),
        catalog,
        version=app.get("version"),
    )
    return strategy, status


def estimate_acme_costs() -> PortfolioCostReport:
    """Estimate ASSUMED costs for cleaned synthetic Acme apps (no DB required)."""
    portfolio = _clean_portfolio()
    catalog = load_technology_catalog()
    counts = _counts(portfolio)
    graph, _n, _e, project_id = build_acme_graph()
    in_deg, out_deg = _degree_maps(graph)
    sensitive = _sensitive_db_apps(portfolio)

    estimates: list[ApplicationCostEstimate] = []
    for app in portfolio["applications"]:
        app_id = str(app["application_id"])
        strategy, status = _strategy_for(
            app,
            service_count=counts["services"].get(app_id, 0),
            database_count=counts["databases"].get(app_id, 0),
            api_count=counts["apis"].get(app_id, 0),
            in_degree=in_deg.get(app_id, 0),
            out_degree=out_deg.get(app_id, 0),
            catalog=catalog,
        )
        estimates.append(
            estimate_application_cost(
                app,
                strategy=strategy,
                service_count=counts["services"].get(app_id, 0),
                database_count=counts["databases"].get(app_id, 0),
                api_count=counts["apis"].get(app_id, 0),
                in_degree=in_deg.get(app_id, 0),
                out_degree=out_deg.get(app_id, 0),
                has_sensitive_database=app_id in sensitive,
                catalog_status=status,
            )
        )
    return PortfolioCostReport(
        project_external_id=project_id,
        disclaimer=COST_DISCLAIMER,
        estimates=estimates,
    )


def estimate_project_costs_from_db(
    session: Session,
    project_external_id: str = "PROJ-ACME-001",
) -> PortfolioCostReport:
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is None:
        raise ValueError(f"Project not found: {project_external_id}")

    catalog = load_technology_catalog()
    graph, _n, _e = load_project_graph_from_db(session, project_external_id)
    in_deg, out_deg = _degree_maps(graph)

    apps = session.scalars(
        select(Application).where(Application.project_id == project.id)
    ).all()
    sensitive_ids: set[str] = set()
    for app in apps:
        for db in app.databases or []:
            if db.contains_sensitive_data:
                sensitive_ids.add(app.external_id)

    estimates: list[ApplicationCostEstimate] = []
    for app in apps:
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
        service_count = len(app.services) if app.services is not None else 0
        database_count = len(app.databases) if app.databases is not None else 0
        api_count = len(app.apis) if app.apis is not None else 0
        strategy, status = _strategy_for(
            row,
            service_count=service_count,
            database_count=database_count,
            api_count=api_count,
            in_degree=in_deg.get(app.external_id, 0),
            out_degree=out_deg.get(app.external_id, 0),
            catalog=catalog,
        )
        estimates.append(
            estimate_application_cost(
                row,
                strategy=strategy,
                service_count=service_count,
                database_count=database_count,
                api_count=api_count,
                in_degree=in_deg.get(app.external_id, 0),
                out_degree=out_deg.get(app.external_id, 0),
                has_sensitive_database=app.external_id in sensitive_ids,
                catalog_status=status,
            )
        )
    return PortfolioCostReport(
        project_external_id=project_external_id,
        disclaimer=COST_DISCLAIMER,
        estimates=estimates,
    )


def persist_cost_estimates(
    session: Session,
    report: PortfolioCostReport,
    *,
    replace_existing: bool = True,
) -> int:
    """Write ApplicationCostEstimate rows into the Stage 2 cost_estimates table."""
    project = session.scalar(
        select(Project).where(Project.external_id == report.project_external_id)
    )
    if project is None:
        raise ValueError(f"Project not found: {report.project_external_id}")

    apps = {
        a.external_id: a
        for a in session.scalars(
            select(Application).where(Application.project_id == project.id)
        ).all()
    }
    if replace_existing:
        app_ids = [a.id for a in apps.values()]
        if app_ids:
            session.execute(
                delete(CostEstimate).where(CostEstimate.application_id.in_(app_ids))
            )
            session.flush()

    stored = 0
    for estimate in report.estimates:
        application = apps.get(estimate.application_id)
        if application is None:
            continue
        session.add(
            CostEstimate(
                application_id=application.id,
                external_id=estimate.external_id,
                currency=estimate.currency,
                one_time_low=estimate.one_time.low,
                one_time_base=estimate.one_time.base,
                one_time_high=estimate.one_time.high,
                monthly_low=estimate.monthly.low,
                monthly_base=estimate.monthly.base,
                monthly_high=estimate.monthly.high,
                assumptions=estimate.assumptions_text(),
                breakdown_json=estimate.breakdown_json(),
                confidence=estimate.confidence,
            )
        )
        stored += 1
    session.flush()
    return stored


def write_cost_report(
    report: PortfolioCostReport,
    path: Path = DEFAULT_COST_REPORT_PATH,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path


def cost_summary(report: PortfolioCostReport) -> dict[str, Any]:
    payload = report.to_dict()
    return {
        "project_external_id": payload["project_external_id"],
        "disclaimer": payload["disclaimer"],
        "application_count": payload["application_count"],
        "currency": payload["currency"],
        "totals": payload["totals"],
        "top_by_year1_base": payload["top_by_year1_base"],
    }

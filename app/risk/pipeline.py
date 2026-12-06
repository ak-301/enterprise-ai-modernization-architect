"""Stage 8 orchestration: assess portfolio risks from Acme inventory or DB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.analysis.factors import catalog_status_for_tech
from app.graph.builder import build_acme_graph, load_project_graph_from_db
from app.ingestion.dedupe import dedupe_applications
from app.ingestion.enrich import enrich_applications, enrich_dependencies, filter_storeable
from app.ingestion.normalize import normalize_portfolio
from app.ingestion.parse import parse_acme_raw
from app.models import Application, Project, Risk
from app.risk.models import ApplicationRiskProfile, PortfolioRiskReport
from app.risk.rules import assess_application_risks
from app.risk.scoring import RISK_FORMULA
from app.synthetic.acme import REPO_ROOT, load_technology_catalog

PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "acme"
DEFAULT_RISK_REPORT_PATH = PROCESSED_DIR / "risk_report.json"


def _clean_portfolio() -> dict[str, Any]:
    raw = parse_acme_raw()
    normalized = normalize_portfolio(raw)
    kept, rejected, _ = dedupe_applications(normalized["applications"])
    normalized["applications"] = enrich_applications(kept)
    normalized["dependencies"] = enrich_dependencies(normalized["dependencies"])
    return filter_storeable(normalized, rejected_application_ids=set(rejected))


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


def _apps_in_cycles(graph: Any) -> set[str]:
    import networkx as nx

    app_nodes = [n for n in graph.nodes if str(n).startswith("application:")]
    subgraph = graph.subgraph(app_nodes).copy()
    in_cycle: set[str] = set()
    for cycle in nx.simple_cycles(subgraph):
        for node in cycle:
            in_cycle.add(str(node).split(":", 1)[1])
    return in_cycle


def _sensitive_db_apps(portfolio: dict[str, Any]) -> set[str]:
    sensitive: set[str] = set()
    for row in portfolio["databases"]:
        flag = row.get("contains_sensitive_data")
        if flag is True or str(flag).lower() in {"true", "1", "yes"}:
            app_id = row.get("application_id")
            if app_id:
                sensitive.add(str(app_id))
    return sensitive


def assess_acme_risks() -> PortfolioRiskReport:
    """Assess risks for cleaned synthetic Acme applications (no DB required)."""
    portfolio = _clean_portfolio()
    catalog = load_technology_catalog()
    graph, _n, _e, project_id = build_acme_graph()
    in_deg, out_deg = _degree_maps(graph)
    cyclic = _apps_in_cycles(graph)
    sensitive = _sensitive_db_apps(portfolio)

    profiles: list[ApplicationRiskProfile] = []
    for app in portfolio["applications"]:
        app_id = str(app["application_id"])
        status = catalog_status_for_tech(
            app.get("technology"),
            catalog,
            version=app.get("version"),
        )
        findings = assess_application_risks(
            app,
            in_degree=in_deg.get(app_id, 0),
            out_degree=out_deg.get(app_id, 0),
            has_sensitive_database=app_id in sensitive,
            in_cycle=app_id in cyclic,
            catalog_status=status,
        )
        profiles.append(
            ApplicationRiskProfile(
                application_id=app_id,
                name=str(app.get("application_name") or ""),
                criticality=str(app.get("criticality") or "medium"),
                findings=findings,
            )
        )
    return PortfolioRiskReport(
        project_external_id=project_id,
        formula=RISK_FORMULA,
        profiles=profiles,
    )


def assess_project_risks_from_db(
    session: Session,
    project_external_id: str = "PROJ-ACME-001",
) -> PortfolioRiskReport:
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is None:
        raise ValueError(f"Project not found: {project_external_id}")

    catalog = load_technology_catalog()
    graph, _n, _e = load_project_graph_from_db(session, project_external_id)
    in_deg, out_deg = _degree_maps(graph)
    cyclic = _apps_in_cycles(graph)

    apps = session.scalars(
        select(Application).where(Application.project_id == project.id)
    ).all()
    sensitive_ids: set[str] = set()
    for app in apps:
        for db in app.databases or []:
            if db.contains_sensitive_data:
                sensitive_ids.add(app.external_id)

    profiles: list[ApplicationRiskProfile] = []
    for app in apps:
        row = {
            "application_id": app.external_id,
            "application_name": app.name,
            "owner": app.owner,
            "technology": app.technology,
            "version": app.version,
            "criticality": app.criticality.value,
            "deployment_model": app.deployment_model.value,
            "notes": app.description,
            "is_active": app.is_active,
        }
        status = catalog_status_for_tech(app.technology, catalog, version=app.version)
        findings = assess_application_risks(
            row,
            in_degree=in_deg.get(app.external_id, 0),
            out_degree=out_deg.get(app.external_id, 0),
            has_sensitive_database=app.external_id in sensitive_ids,
            in_cycle=app.external_id in cyclic,
            catalog_status=status,
        )
        profiles.append(
            ApplicationRiskProfile(
                application_id=app.external_id,
                name=app.name,
                criticality=app.criticality.value,
                findings=findings,
            )
        )
    return PortfolioRiskReport(
        project_external_id=project_external_id,
        formula=RISK_FORMULA,
        profiles=profiles,
    )


def persist_risk_findings(
    session: Session,
    report: PortfolioRiskReport,
    *,
    replace_existing: bool = True,
) -> int:
    """Write RiskFinding rows into the Stage 2 risks table."""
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
            session.execute(delete(Risk).where(Risk.application_id.in_(app_ids)))
            session.flush()

    stored = 0
    for profile in report.profiles:
        application = apps.get(profile.application_id)
        if application is None:
            continue
        for finding in profile.findings:
            session.add(
                Risk(
                    application_id=application.id,
                    external_id=finding.external_id,
                    category=finding.category,
                    title=finding.title,
                    description=finding.description,
                    severity=finding.severity,
                    likelihood=finding.likelihood,
                    impact=finding.impact,
                    score=finding.score,
                    mitigation=finding.mitigation,
                    evidence_ids=list(finding.evidence_ids) or None,
                )
            )
            stored += 1
    session.flush()
    return stored


def write_risk_report(
    report: PortfolioRiskReport,
    path: Path = DEFAULT_RISK_REPORT_PATH,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path


def risk_summary(report: PortfolioRiskReport) -> dict[str, Any]:
    payload = report.to_dict()
    return {
        "project_external_id": payload["project_external_id"],
        "formula": payload["formula"],
        "application_count": payload["application_count"],
        "finding_count": payload["finding_count"],
        "severity_counts": payload["severity_counts"],
        "category_counts": payload["category_counts"],
        "top_applications": payload["top_applications"],
    }

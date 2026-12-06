"""Stage 10 orchestration: plan migration waves from Acme inventory or DB."""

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
from app.graph.builder import build_acme_graph, load_project_graph_from_db
from app.ingestion.dedupe import dedupe_applications
from app.ingestion.enrich import enrich_applications, enrich_dependencies, filter_storeable
from app.ingestion.normalize import normalize_portfolio
from app.ingestion.parse import parse_acme_raw
from app.migration.models import PortfolioWavePlan, WaveMembership
from app.migration.rules import build_membership, group_into_waves
from app.models import Application, MigrationWave, MigrationWaveMembership, Project
from app.models.enums import ModernizationStrategy
from app.risk.rules import assess_application_risks
from app.synthetic.acme import REPO_ROOT, load_technology_catalog

PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "acme"
DEFAULT_WAVE_REPORT_PATH = PROCESSED_DIR / "migration_waves.json"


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


def _apps_in_cycles(graph: Any) -> set[str]:
    import networkx as nx

    app_nodes = [n for n in graph.nodes if str(n).startswith("application:")]
    subgraph = graph.subgraph(app_nodes).copy()
    in_cycle: set[str] = set()
    for cycle in nx.simple_cycles(subgraph):
        for node in cycle:
            in_cycle.add(str(node).split(":", 1)[1])
    return in_cycle


def _upstream_apps(graph: Any, app_id: str) -> list[str]:
    node = f"application:{app_id}"
    if node not in graph:
        return []
    upstream: list[str] = []
    for pred in graph.predecessors(node):
        key = str(pred)
        if key.startswith("application:"):
            upstream.append(key.split(":", 1)[1])
    return sorted(upstream)


def _sensitive_db_apps(portfolio: dict[str, Any]) -> set[str]:
    sensitive: set[str] = set()
    for row in portfolio["databases"]:
        flag = row.get("contains_sensitive_data")
        if flag is True or str(flag).lower() in {"true", "1", "yes"}:
            app_id = row.get("application_id")
            if app_id:
                sensitive.add(str(app_id))
    return sensitive


def _plan_for_apps(
    apps: list[dict[str, Any]],
    *,
    project_id: str,
    counts: dict[str, dict[str, int]],
    in_deg: dict[str, int],
    out_deg: dict[str, int],
    cyclic: set[str],
    sensitive: set[str],
    catalog: dict[str, Any],
    graph: Any,
) -> PortfolioWavePlan:
    memberships: list[WaveMembership] = []
    for app in apps:
        app_id = str(app["application_id"])
        sc = counts["services"].get(app_id, 0)
        dc = counts["databases"].get(app_id, 0)
        ac = counts["apis"].get(app_id, 0)
        assessment = assess_application(
            app,
            service_count=sc,
            database_count=dc,
            api_count=ac,
            in_degree=in_deg.get(app_id, 0),
            out_degree=out_deg.get(app_id, 0),
            catalog=catalog,
        )
        strategy = (
            assessment.primary_strategy.strategy.value
            if assessment.primary_strategy
            else ModernizationStrategy.REHOST.value
        )
        status = catalog_status_for_tech(
            app.get("technology"), catalog, version=app.get("version")
        )
        findings = assess_application_risks(
            app,
            in_degree=in_deg.get(app_id, 0),
            out_degree=out_deg.get(app_id, 0),
            has_sensitive_database=app_id in sensitive,
            in_cycle=app_id in cyclic,
            catalog_status=status,
        )
        max_risk = max((f.score for f in findings), default=0.0)
        cost = estimate_application_cost(
            app,
            strategy=strategy,
            service_count=sc,
            database_count=dc,
            api_count=ac,
            in_degree=in_deg.get(app_id, 0),
            out_degree=out_deg.get(app_id, 0),
            has_sensitive_database=app_id in sensitive,
            catalog_status=status,
        )
        memberships.append(
            build_membership(
                app,
                strategy=strategy,
                in_degree=in_deg.get(app_id, 0),
                out_degree=out_deg.get(app_id, 0),
                in_cycle=app_id in cyclic,
                max_risk_score=max_risk,
                effort_one_time_base=cost.one_time.base,
                upstream_app_ids=_upstream_apps(graph, app_id),
            )
        )
    return PortfolioWavePlan(
        project_external_id=project_id,
        waves=group_into_waves(memberships),
    )


def plan_acme_waves() -> PortfolioWavePlan:
    portfolio = _clean_portfolio()
    catalog = load_technology_catalog()
    counts = _counts(portfolio)
    graph, _n, _e, project_id = build_acme_graph()
    in_deg, out_deg = _degree_maps(graph)
    cyclic = _apps_in_cycles(graph)
    sensitive = _sensitive_db_apps(portfolio)
    return _plan_for_apps(
        portfolio["applications"],
        project_id=project_id,
        counts=counts,
        in_deg=in_deg,
        out_deg=out_deg,
        cyclic=cyclic,
        sensitive=sensitive,
        catalog=catalog,
        graph=graph,
    )


def plan_project_waves_from_db(
    session: Session,
    project_external_id: str = "PROJ-ACME-001",
) -> PortfolioWavePlan:
    project = session.scalar(
        select(Project).where(Project.external_id == project_external_id)
    )
    if project is None:
        raise ValueError(f"Project not found: {project_external_id}")

    catalog = load_technology_catalog()
    graph, _n, _e = load_project_graph_from_db(session, project_external_id)
    in_deg, out_deg = _degree_maps(graph)
    cyclic = _apps_in_cycles(graph)

    apps_orm = session.scalars(
        select(Application).where(Application.project_id == project.id)
    ).all()
    sensitive: set[str] = set()
    apps: list[dict[str, Any]] = []
    counts: dict[str, dict[str, int]] = {
        "services": defaultdict(int),
        "databases": defaultdict(int),
        "apis": defaultdict(int),
    }
    for app in apps_orm:
        for db in app.databases or []:
            if db.contains_sensitive_data:
                sensitive.add(app.external_id)
        counts["services"][app.external_id] = len(app.services or [])
        counts["databases"][app.external_id] = len(app.databases or [])
        counts["apis"][app.external_id] = len(app.apis or [])
        apps.append(
            {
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
        )
    return _plan_for_apps(
        apps,
        project_id=project_external_id,
        counts=counts,
        in_deg=in_deg,
        out_deg=out_deg,
        cyclic=cyclic,
        sensitive=sensitive,
        catalog=catalog,
        graph=graph,
    )


def persist_wave_plan(
    session: Session,
    plan: PortfolioWavePlan,
    *,
    replace_existing: bool = True,
) -> int:
    project = session.scalar(
        select(Project).where(Project.external_id == plan.project_external_id)
    )
    if project is None:
        raise ValueError(f"Project not found: {plan.project_external_id}")

    apps = {
        a.external_id: a
        for a in session.scalars(
            select(Application).where(Application.project_id == project.id)
        ).all()
    }
    if replace_existing:
        existing = session.scalars(
            select(MigrationWave).where(MigrationWave.project_id == project.id)
        ).all()
        wave_ids = [w.id for w in existing]
        if wave_ids:
            session.execute(
                delete(MigrationWaveMembership).where(
                    MigrationWaveMembership.wave_id.in_(wave_ids)
                )
            )
            session.execute(
                delete(MigrationWave).where(MigrationWave.id.in_(wave_ids))
            )
            session.flush()

    stored = 0
    for wave in plan.waves:
        orm_wave = MigrationWave(
            project_id=project.id,
            external_id=wave.external_id,
            wave_number=wave.wave_number,
            name=wave.name,
            rationale=wave.rationale,
        )
        session.add(orm_wave)
        session.flush()
        for member in wave.memberships:
            application = apps.get(member.application_id)
            if application is None:
                continue
            session.add(
                MigrationWaveMembership(
                    wave_id=orm_wave.id,
                    application_id=application.id,
                    rationale=member.rationale,
                    prerequisites=list(member.prerequisites) or None,
                    blockers=list(member.blockers) or None,
                )
            )
            stored += 1
    session.flush()
    return stored


def write_wave_report(
    plan: PortfolioWavePlan,
    path: Path = DEFAULT_WAVE_REPORT_PATH,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path


def wave_summary(plan: PortfolioWavePlan) -> dict[str, Any]:
    payload = plan.to_dict()
    return {
        "project_external_id": payload["project_external_id"],
        "wave_count": payload["wave_count"],
        "application_count": payload["application_count"],
        "waves": [
            {
                "wave_number": w["wave_number"],
                "name": w["name"],
                "application_count": w["application_count"],
                "application_ids": [m["application_id"] for m in w["memberships"]],
            }
            for w in payload["waves"]
        ],
    }

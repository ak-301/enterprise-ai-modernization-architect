"""Inventory + dependency tools (Stages 4-5 wrappers)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.graph.models import GraphEdge
from app.models import Application, Project
from app.tools.portfolio import (
    DEFAULT_PROJECT_ID,
    acme_portfolio,
    load_graph_analysis,
    load_graph_edges,
    source_label,
)


def _truthy(flag: Any) -> bool:
    return flag is True or str(flag).lower() in {"true", "1", "yes"}


def _not_found(application_id: str, session: Session | None) -> dict[str, Any]:
    return {
        "found": False,
        "application_id": application_id,
        "source": source_label(session),
    }


def get_application(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> dict[str, Any]:
    """Return inventory facts for one application (Acme files unless ``session`` given)."""
    if session is None:
        return _get_application_from_files(application_id, project_id)

    app = session.scalar(
        select(Application)
        .join(Project, Project.id == Application.project_id)
        .where(Project.external_id == project_id)
        .where(Application.external_id == application_id)
    )
    if app is None:
        return _not_found(application_id, session)
    return {
        "found": True,
        "source": source_label(session),
        "project_external_id": project_id,
        "application_id": app.external_id,
        "name": app.name,
        "owner": app.owner,
        "business_unit": app.business_unit,
        "technology": app.technology,
        "version": app.version,
        "criticality": app.criticality.value,
        "environment": app.environment.value,
        "deployment_model": app.deployment_model.value,
        "age_years": app.age_years,
        "description": app.description,
        "is_active": app.is_active,
        "service_count": len(app.services or []),
        "database_count": len(app.databases or []),
        "api_count": len(app.apis or []),
        "has_sensitive_database": any(d.contains_sensitive_data for d in app.databases or []),
    }


def _get_application_from_files(application_id: str, project_id: str) -> dict[str, Any]:
    if project_id != DEFAULT_PROJECT_ID:
        return _not_found(application_id, None)
    portfolio = acme_portfolio()
    row = next(
        (a for a in portfolio["applications"] if str(a["application_id"]) == application_id),
        None,
    )
    if row is None:
        return _not_found(application_id, None)
    databases = [d for d in portfolio["databases"] if d.get("application_id") == application_id]
    return {
        "found": True,
        "source": source_label(None),
        "project_external_id": project_id,
        "application_id": application_id,
        "name": row.get("application_name"),
        "owner": row.get("owner"),
        "business_unit": row.get("business_unit"),
        "technology": row.get("technology"),
        "version": row.get("version"),
        "criticality": str(row.get("criticality") or "medium"),
        "environment": row.get("environment"),
        "deployment_model": row.get("deployment_model"),
        "age_years": row.get("age_years"),
        "description": row.get("notes"),
        "is_active": row.get("is_active", True),
        "service_count": sum(
            1 for s in portfolio["services"] if s.get("application_id") == application_id
        ),
        "database_count": len(databases),
        "api_count": sum(
            1 for a in portfolio["apis"] if a.get("application_id") == application_id
        ),
        "has_sensitive_database": any(_truthy(d.get("contains_sensitive_data")) for d in databases),
    }


def _edge_dict(edge: GraphEdge, *, peer_key: str) -> dict[str, Any]:
    asset_type, _, external_id = peer_key.partition(":")
    return {
        "dependency_id": edge.external_id,
        "dependency_type": edge.dependency_type,
        "peer_key": peer_key,
        "peer_asset_type": asset_type,
        "peer_id": external_id,
        "criticality": edge.criticality,
        "latency_ms": edge.latency_ms,
        "traffic_per_day": edge.traffic_per_day,
    }


def search_dependencies(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> dict[str, Any]:
    """List direct upstream (callers) and downstream (callees) dependencies."""
    key = f"application:{application_id}"
    edges = load_graph_edges(session, project_id)
    downstream = [_edge_dict(e, peer_key=e.target_key) for e in edges if e.source_key == key]
    upstream = [_edge_dict(e, peer_key=e.source_key) for e in edges if e.target_key == key]
    return {
        "found": bool(upstream or downstream),
        "source": source_label(session),
        "application_id": application_id,
        "upstream": upstream,
        "downstream": downstream,
        "upstream_application_ids": sorted(
            d["peer_id"] for d in upstream if d["peer_asset_type"] == "application"
        ),
        "downstream_application_ids": sorted(
            d["peer_id"] for d in downstream if d["peer_asset_type"] == "application"
        ),
        "dependency_ids": sorted(d["dependency_id"] for d in upstream + downstream),
    }


def query_dependency_graph(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> dict[str, Any]:
    """Degree / hub / bottleneck / cycle signals from the Stage 5 graph analysis."""
    key = f"application:{application_id}"
    analysis = load_graph_analysis(session, project_id)
    score = next((s for s in analysis.node_scores if s.key == key), None)
    if score is None:
        return _not_found(application_id, session)

    cycles = [cycle for cycle in analysis.cycles if key in cycle]
    signals: list[str] = []
    if key in analysis.hubs_by_in_degree:
        signals.append("hub")
    if key in analysis.bottleneck_nodes:
        signals.append("bottleneck")
    if cycles:
        signals.append("in_cycle")
    if key in analysis.leaf_nodes:
        signals.append("leaf")
    return {
        "found": True,
        "source": source_label(session),
        "application_id": application_id,
        "in_degree": score.in_degree,
        "out_degree": score.out_degree,
        "degree": score.degree,
        "betweenness": score.betweenness,
        "depth": score.depth,
        "is_hub": key in analysis.hubs_by_in_degree,
        "is_bottleneck": key in analysis.bottleneck_nodes,
        "in_cycle": bool(cycles),
        "cycles": cycles,
        "signals": signals,
    }

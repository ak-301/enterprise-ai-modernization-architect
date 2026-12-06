"""Transparent factor scoring for modernization pressure (0-100 each)."""

from __future__ import annotations

from typing import Any

from app.analysis.models import FactorScore

# Weights must sum to 1.0 — interview-defensible, documented constants.
FACTOR_WEIGHTS: dict[str, float] = {
    "age": 0.15,
    "tech_lifecycle": 0.25,
    "complexity": 0.15,
    "dependency_coupling": 0.20,
    "cloud_readiness_gap": 0.15,
    "technical_debt": 0.10,
}

_UNSUPPORTED = {"vb6", "cobol"}


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def score_age(age_years: float | None) -> FactorScore:
    if age_years is None:
        score = 40.0
        why = "Age unknown — neutral-high pressure"
    elif age_years >= 20:
        score = 95.0
        why = f"Age {age_years:.0f}y — legacy tenure"
    elif age_years >= 12:
        score = 75.0
        why = f"Age {age_years:.0f}y — aging platform"
    elif age_years >= 7:
        score = 55.0
        why = f"Age {age_years:.0f}y — mid-life"
    else:
        score = 25.0
        why = f"Age {age_years:.0f}y — relatively young"
    return FactorScore("age", score, FACTOR_WEIGHTS["age"], why)


def score_tech_lifecycle(
    technology: str | None,
    *,
    catalog_status: str | None = None,
) -> FactorScore:
    tech = (technology or "").strip().lower()
    status = (catalog_status or "").strip().lower()
    if tech in _UNSUPPORTED or status in {"unsupported", "end_of_support"}:
        score = 100.0
        why = f"Technology '{technology}' unsupported / end-of-support"
    elif tech == "cobol" or status == "legacy":
        score = 90.0
        why = f"Technology '{technology}' legacy runtime"
    elif status == "maintenance":
        score = 70.0
        why = f"Technology '{technology}' in maintenance lifecycle"
    elif tech in {".net", "java", "python", "node.js"} and status in {"", "supported"}:
        score = 35.0
        why = f"Technology '{technology}' generally supported"
    elif not tech:
        score = 50.0
        why = "Technology unknown"
    else:
        score = 45.0
        why = f"Technology '{technology}' — moderate lifecycle pressure"
    return FactorScore(
        "tech_lifecycle",
        score,
        FACTOR_WEIGHTS["tech_lifecycle"],
        why,
    )


def score_complexity(
    *,
    service_count: int,
    database_count: int,
    api_count: int,
) -> FactorScore:
    raw = service_count * 12 + database_count * 10 + api_count * 8
    score = _clamp(float(raw))
    why = (
        f"{service_count} services, {database_count} DBs, {api_count} APIs "
        f"(complexity proxy={raw})"
    )
    return FactorScore("complexity", score, FACTOR_WEIGHTS["complexity"], why)


def score_dependency_coupling(
    *,
    in_degree: int,
    out_degree: int,
) -> FactorScore:
    # High in-degree (hubs) raises migration pressure / blast radius.
    raw = in_degree * 18 + out_degree * 6
    score = _clamp(float(raw))
    why = f"Graph coupling in_degree={in_degree}, out_degree={out_degree}"
    return FactorScore(
        "dependency_coupling",
        score,
        FACTOR_WEIGHTS["dependency_coupling"],
        why,
    )


def score_cloud_readiness_gap(deployment_model: str | None) -> FactorScore:
    model = (deployment_model or "on_prem").strip().lower()
    readiness = {
        "cloud": 90.0,
        "saas": 95.0,
        "hybrid": 55.0,
        "on_prem": 25.0,
        "mainframe": 10.0,
    }.get(model, 40.0)
    gap = _clamp(100.0 - readiness)
    why = f"Deployment '{model}' → readiness {readiness:.0f}, gap {gap:.0f}"
    return FactorScore(
        "cloud_readiness_gap",
        gap,
        FACTOR_WEIGHTS["cloud_readiness_gap"],
        why,
    )


def score_technical_debt(app: dict[str, Any]) -> FactorScore:
    score = 20.0
    reasons: list[str] = []
    notes = str(app.get("notes") or "").lower()
    tech = str(app.get("technology") or "").lower()
    version = str(app.get("version") or "")
    owner = app.get("owner")
    is_active = app.get("is_active", True)

    if not is_active or "stale" in notes or "retired" in notes:
        score += 40.0
        reasons.append("stale/retired signals")
    if tech == "vb6":
        score += 35.0
        reasons.append("VB6 unsupported stack")
    if version == "not-a-semver":
        score += 15.0
        reasons.append("invalid version metadata")
    if owner is None or (isinstance(owner, str) and not owner.strip()):
        score += 15.0
        reasons.append("missing owner")
    score = _clamp(score)
    why = "; ".join(reasons) if reasons else "No major debt signals"
    return FactorScore(
        "technical_debt",
        score,
        FACTOR_WEIGHTS["technical_debt"],
        why,
    )


def catalog_status_for_tech(
    technology: str | None,
    catalog: dict[str, Any] | None,
    version: str | None = None,
) -> str | None:
    """Best-effort lifecycle status from Stage 3 technology_catalog.yaml."""
    if not technology or not catalog:
        return None
    techs = catalog.get("technologies") or []
    name = technology.strip().lower()
    matches = [t for t in techs if str(t.get("name", "")).strip().lower() == name]
    if not matches:
        return None
    if version:
        major = str(version).split(".", 1)[0]
        versioned = [
            t
            for t in matches
            if major in str(t.get("external_id", "")) or major in str(t.get("name", ""))
        ]
        if versioned:
            matches = versioned
    priority = {
        "unsupported": 5,
        "end_of_support": 4,
        "legacy": 3,
        "maintenance": 2,
        "supported": 1,
    }
    # With a version pin, take that entry's status; otherwise use worst-case.
    matches.sort(
        key=lambda t: priority.get(str(t.get("lifecycle_status", "")).lower(), 0),
        reverse=version is None,
    )
    return str(matches[0].get("lifecycle_status") or "") or None


def compute_factor_scores(
    app: dict[str, Any],
    *,
    service_count: int = 0,
    database_count: int = 0,
    api_count: int = 0,
    in_degree: int = 0,
    out_degree: int = 0,
    catalog: dict[str, Any] | None = None,
) -> list[FactorScore]:
    age = app.get("age_years")
    age_f = float(age) if age is not None else None
    status = catalog_status_for_tech(
        app.get("technology"),
        catalog,
        version=app.get("version"),
    )
    return [
        score_age(age_f),
        score_tech_lifecycle(app.get("technology"), catalog_status=status),
        score_complexity(
            service_count=service_count,
            database_count=database_count,
            api_count=api_count,
        ),
        score_dependency_coupling(in_degree=in_degree, out_degree=out_degree),
        score_cloud_readiness_gap(app.get("deployment_model")),
        score_technical_debt(app),
    ]


def weighted_modernization_score(factors: list[FactorScore]) -> float:
    total_w = sum(f.weight for f in factors) or 1.0
    return round(sum(f.weighted for f in factors) / total_w, 2)

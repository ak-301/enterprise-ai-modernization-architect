"""Engine tools: strategy, risk, cost, wave membership (Stages 7-10 wrappers)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.cost.rates import COST_DISCLAIMER
from app.tools.portfolio import (
    DEFAULT_PROJECT_ID,
    load_analysis,
    load_cost_report,
    load_risk_report,
    load_wave_plan,
    source_label,
)


def _not_found(application_id: str, session: Session | None) -> dict[str, Any]:
    return {
        "found": False,
        "application_id": application_id,
        "source": source_label(session),
    }


def evaluate_modernization_strategy(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> dict[str, Any]:
    """Stage 7 assessment (score, factors, ranked 6R candidates) for one application."""
    analysis = load_analysis(session, project_id)
    assessment = next(
        (a for a in analysis.assessments if a.application_id == application_id), None
    )
    if assessment is None:
        return _not_found(application_id, session)
    payload = assessment.to_dict()
    primary = payload["primary_strategy"]
    return {
        **payload,
        "found": True,
        "source": source_label(session),
        "evidence_ids": list(primary["evidence_ids"]) if primary else [],
    }


def calculate_risk(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> dict[str, Any]:
    """Stage 8 risk profile (findings sorted by score) for one application."""
    report = load_risk_report(session, project_id)
    profile = next((p for p in report.profiles if p.application_id == application_id), None)
    if profile is None:
        return _not_found(application_id, session)
    payload = profile.to_dict()
    evidence: list[str] = []
    for finding in payload["findings"]:
        for ev in finding["evidence_ids"]:
            if ev not in evidence:
                evidence.append(ev)
    return {
        **payload,
        "found": True,
        "source": source_label(session),
        "formula": report.formula,
        "evidence_ids": evidence,
    }


def calculate_cost(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> dict[str, Any]:
    """Stage 9 ASSUMED cost bands for one application (never presented as quotes)."""
    report = load_cost_report(session, project_id)
    estimate = next((e for e in report.estimates if e.application_id == application_id), None)
    if estimate is None:
        return _not_found(application_id, session)
    return {
        **estimate.to_dict(),
        "found": True,
        "source": source_label(session),
        "disclaimer": report.disclaimer or COST_DISCLAIMER,
    }


def generate_migration_wave(
    application_id: str,
    *,
    session: Session | None = None,
    project_id: str = DEFAULT_PROJECT_ID,
) -> dict[str, Any]:
    """Stage 10 plan membership for one application (wave, prerequisites, blockers)."""
    plan = load_wave_plan(session, project_id)
    for wave in plan.waves:
        for member in wave.memberships:
            if member.application_id == application_id:
                return {
                    "found": True,
                    "source": source_label(session),
                    "application_id": application_id,
                    "wave_number": wave.wave_number,
                    "wave_external_id": wave.external_id,
                    "wave_name": wave.name,
                    "wave_rationale": wave.rationale,
                    "wave_application_count": len(wave.memberships),
                    "membership": member.to_dict(),
                }
    return _not_found(application_id, session)

"""Integration: Stage 4 load + Stage 8 risk assess/persist."""

from __future__ import annotations

from app.ingestion.pipeline import run_acme_pipeline
from app.models import Risk
from app.risk.pipeline import (
    assess_project_risks_from_db,
    persist_risk_findings,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def test_assess_and_persist_acme_risks(db_session: Session) -> None:
    run_acme_pipeline(db_session, persist=True, write_report=False)
    report = assess_project_risks_from_db(db_session, "PROJ-ACME-001")
    assert sum(p.finding_count for p in report.profiles) >= 10

    stored = persist_risk_findings(db_session, report, replace_existing=True)
    assert stored >= 10
    count = db_session.scalar(select(func.count()).select_from(Risk))
    assert count == stored

    sample = db_session.scalars(select(Risk).limit(1)).first()
    assert sample is not None
    assert sample.score == float(sample.likelihood * sample.impact)
    assert sample.evidence_ids

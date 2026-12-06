"""Integration: Stage 4 load + Stage 7 analysis from PostgreSQL."""

from __future__ import annotations

from app.analysis.pipeline import analyze_project_from_db
from app.ingestion.pipeline import run_acme_pipeline
from app.models.enums import ModernizationStrategy
from sqlalchemy.orm import Session


def test_analyze_persisted_acme_portfolio(db_session: Session) -> None:
    run_acme_pipeline(db_session, persist=True, write_report=False)
    analysis = analyze_project_from_db(db_session, "PROJ-ACME-001")
    assert len(analysis.assessments) >= 10
    stale = next(a for a in analysis.assessments if a.application_id == "APP-STALE-001")
    assert stale.primary_strategy is not None
    assert stale.primary_strategy.strategy == ModernizationStrategy.RETIRE

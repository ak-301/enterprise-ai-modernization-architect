"""Integration: Stage 4 load + Stage 9 cost estimate/persist."""

from __future__ import annotations

from app.cost.pipeline import (
    estimate_project_costs_from_db,
    persist_cost_estimates,
)
from app.ingestion.pipeline import run_acme_pipeline
from app.models import CostEstimate
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def test_estimate_and_persist_acme_costs(db_session: Session) -> None:
    run_acme_pipeline(db_session, persist=True, write_report=False)
    report = estimate_project_costs_from_db(db_session, "PROJ-ACME-001")
    assert len(report.estimates) >= 10

    stored = persist_cost_estimates(db_session, report, replace_existing=True)
    assert stored >= 10
    count = db_session.scalar(select(func.count()).select_from(CostEstimate))
    assert count == stored

    sample = db_session.scalars(select(CostEstimate).limit(1)).first()
    assert sample is not None
    assert sample.one_time_low <= sample.one_time_base <= sample.one_time_high
    assert sample.monthly_low <= sample.monthly_base <= sample.monthly_high
    assert "ASSUMED" in sample.assumptions
    assert sample.breakdown_json is not None
    assert "categories" in sample.breakdown_json

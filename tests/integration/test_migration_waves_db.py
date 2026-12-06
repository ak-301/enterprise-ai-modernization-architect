"""Integration: Stage 4 load + Stage 10 wave plan/persist."""

from __future__ import annotations

from app.ingestion.pipeline import run_acme_pipeline
from app.migration.pipeline import persist_wave_plan, plan_project_waves_from_db
from app.models import MigrationWave, MigrationWaveMembership
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def test_plan_and_persist_acme_waves(db_session: Session) -> None:
    run_acme_pipeline(db_session, persist=True, write_report=False)
    plan = plan_project_waves_from_db(db_session, "PROJ-ACME-001")
    assert sum(len(w.memberships) for w in plan.waves) >= 10

    stored = persist_wave_plan(db_session, plan, replace_existing=True)
    assert stored >= 10
    wave_count = db_session.scalar(select(func.count()).select_from(MigrationWave))
    assert wave_count == len(plan.waves)
    member_count = db_session.scalar(
        select(func.count()).select_from(MigrationWaveMembership)
    )
    assert member_count == stored

"""Unit tests for Stage 10 migration wave planner."""

from __future__ import annotations

from app.migration.pipeline import plan_acme_waves, wave_summary
from app.migration.rules import assign_wave_number
from app.models.enums import ModernizationStrategy


def test_retire_goes_to_wave_1() -> None:
    wave, _ = assign_wave_number(
        strategy=ModernizationStrategy.RETIRE.value,
        criticality="low",
        deployment="on_prem",
        in_degree=0,
        out_degree=0,
        in_cycle=False,
        max_risk_score=4,
        is_active=False,
    )
    assert wave == 1


def test_mainframe_or_cycle_goes_to_wave_4() -> None:
    wave, _ = assign_wave_number(
        strategy=ModernizationStrategy.REPLATFORM.value,
        criticality="high",
        deployment="mainframe",
        in_degree=1,
        out_degree=1,
        in_cycle=False,
        max_risk_score=10,
        is_active=True,
    )
    assert wave == 4


def test_hub_prep_wave_0() -> None:
    wave, _ = assign_wave_number(
        strategy=ModernizationStrategy.REHOST.value,
        criticality="critical",
        deployment="hybrid",
        in_degree=4,
        out_degree=2,
        in_cycle=False,
        max_risk_score=12,
        is_active=True,
    )
    assert wave == 0


def test_plan_acme_waves_covers_portfolio() -> None:
    plan = plan_acme_waves()
    assert plan.project_external_id == "PROJ-ACME-001"
    assert plan.waves
    assert sum(len(w.memberships) for w in plan.waves) >= 10
    numbers = [w.wave_number for w in plan.waves]
    assert numbers == sorted(numbers)
    summary = wave_summary(plan)
    assert summary["application_count"] >= 10
    # Every membership has explicit rationale
    for wave in plan.waves:
        for m in wave.memberships:
            assert m.rationale
            assert m.wave_number == wave.wave_number

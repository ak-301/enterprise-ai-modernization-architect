"""Unit tests for Stage 7 modernization analysis engine."""

from __future__ import annotations

from app.analysis.factors import FACTOR_WEIGHTS, compute_factor_scores, weighted_modernization_score
from app.analysis.pipeline import analysis_summary, analyze_acme_portfolio
from app.analysis.strategies import propose_strategies
from app.models.enums import ModernizationStrategy


def test_factor_weights_sum_to_one() -> None:
    assert abs(sum(FACTOR_WEIGHTS.values()) - 1.0) < 1e-9


def test_vb6_stale_app_scores_high_and_retires_or_replaces() -> None:
    app = {
        "application_id": "APP-STALE-001",
        "application_name": "Legacy Fax Bridge",
        "technology": "VB6",
        "version": "6.0",
        "criticality": "low",
        "deployment_model": "on_prem",
        "age_years": 22,
        "notes": "stale record; retired",
        "is_active": False,
        "owner": "retired-ops",
    }
    factors = compute_factor_scores(app, in_degree=0, out_degree=0)
    score = weighted_modernization_score(factors)
    assert score >= 60
    candidates = propose_strategies(app, modernization_score=score, factors=factors)
    assert candidates[0].strategy in {
        ModernizationStrategy.RETIRE,
        ModernizationStrategy.REPLACE,
    }


def test_mainframe_critical_prefers_retain() -> None:
    app = {
        "application_id": "APP-MF-001",
        "application_name": "Legacy Mainframe Adapter",
        "technology": "COBOL",
        "version": "N/A",
        "criticality": "critical",
        "deployment_model": "mainframe",
        "age_years": 28,
        "notes": "",
        "is_active": True,
        "owner": "core-banking",
    }
    factors = compute_factor_scores(app, service_count=1, in_degree=2, out_degree=1)
    score = weighted_modernization_score(factors)
    candidates = propose_strategies(
        app, modernization_score=score, factors=factors, in_degree=2
    )
    assert candidates[0].strategy == ModernizationStrategy.RETAIN


def test_analyze_acme_portfolio_covers_core_apps() -> None:
    analysis = analyze_acme_portfolio()
    assert analysis.project_external_id == "PROJ-ACME-001"
    assert len(analysis.assessments) >= 10
    by_id = {a.application_id: a for a in analysis.assessments}
    assert "APP-IDP-001" in by_id
    assert "APP-PAY-001" in by_id
    assert "APP-DUP-001" not in by_id  # Stage 4 dedupe
    assert by_id["APP-STALE-001"].primary_strategy is not None
    assert by_id["APP-STALE-001"].primary_strategy.strategy == ModernizationStrategy.RETIRE
    # Every assessment exposes transparent factors
    for assessment in analysis.assessments:
        assert len(assessment.factors) == 6
        assert assessment.primary_strategy is not None
        assert assessment.primary_strategy.evidence_ids


def test_payment_or_loan_gets_substantial_strategy() -> None:
    analysis = analyze_acme_portfolio()
    pay = next(a for a in analysis.assessments if a.application_id == "APP-PAY-001")
    assert pay.modernization_score > 40
    assert pay.primary_strategy is not None
    assert pay.primary_strategy.strategy in {
        ModernizationStrategy.REPLATFORM,
        ModernizationStrategy.REFACTOR,
        ModernizationStrategy.REHOST,
    }


def test_analysis_summary_strategy_counts() -> None:
    summary = analysis_summary(analyze_acme_portfolio())
    assert summary["application_count"] >= 10
    assert summary["strategy_counts"]
    assert "retire" in summary["strategy_counts"] or "replace" in summary["strategy_counts"]

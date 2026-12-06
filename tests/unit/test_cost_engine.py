"""Unit tests for Stage 9 cost engine."""

from __future__ import annotations

from app.cost.estimate import band_from_base, estimate_application_cost, size_units
from app.cost.pipeline import cost_summary, estimate_acme_costs
from app.cost.rates import COST_DISCLAIMER, HIGH_FACTOR, LOW_FACTOR
from app.models.enums import ModernizationStrategy


def test_band_factors_are_transparent() -> None:
    band = band_from_base(100.0)
    assert band.base == 100.0
    assert band.low == round(100.0 * LOW_FACTOR, 2)
    assert band.high == round(100.0 * HIGH_FACTOR, 2)


def test_size_units_scale_with_topology() -> None:
    small = size_units(service_count=0, database_count=0, api_count=0)
    large = size_units(
        service_count=4,
        database_count=2,
        api_count=3,
        in_degree=3,
        out_degree=2,
    )
    assert large > small


def test_retire_is_cheaper_than_refactor() -> None:
    app = {
        "application_id": "APP-X",
        "application_name": "Demo",
        "criticality": "medium",
        "deployment_model": "cloud",
        "technology": "Java",
        "version": "17",
    }
    retire = estimate_application_cost(
        app, strategy=ModernizationStrategy.RETIRE.value, service_count=2
    )
    refactor = estimate_application_cost(
        app, strategy=ModernizationStrategy.REFACTOR.value, service_count=2
    )
    assert retire.one_time.base < refactor.one_time.base
    assert retire.monthly.base < refactor.monthly.base
    assert "ASSUMED" in retire.assumptions[0]
    assert retire.one_time.low <= retire.one_time.base <= retire.one_time.high


def test_replace_adds_license_category() -> None:
    app = {
        "application_id": "APP-VB6",
        "application_name": "Legacy",
        "criticality": "high",
        "deployment_model": "on_prem",
        "technology": "VB6",
        "version": "6.0",
    }
    estimate = estimate_application_cost(
        app, strategy=ModernizationStrategy.REPLACE.value
    )
    cats = {c.category for c in estimate.categories}
    assert "replace_license" in cats
    assert estimate.confidence <= 0.85


def test_sensitive_data_raises_database_line() -> None:
    app = {
        "application_id": "APP-PII",
        "application_name": "PII Store",
        "criticality": "critical",
        "deployment_model": "hybrid",
        "technology": "Java",
        "version": "11",
    }
    plain = estimate_application_cost(
        app,
        strategy=ModernizationStrategy.REHOST.value,
        database_count=1,
        has_sensitive_database=False,
    )
    sensitive = estimate_application_cost(
        app,
        strategy=ModernizationStrategy.REHOST.value,
        database_count=1,
        has_sensitive_database=True,
    )
    plain_db = next(c for c in plain.categories if c.category == "database")
    sens_db = next(c for c in sensitive.categories if c.category == "database")
    assert sens_db.band.base > plain_db.band.base


def test_estimate_acme_portfolio_costs() -> None:
    report = estimate_acme_costs()
    assert report.project_external_id == "PROJ-ACME-001"
    assert COST_DISCLAIMER in report.disclaimer
    assert len(report.estimates) >= 10
    assert all(e.one_time.low <= e.one_time.base <= e.one_time.high for e in report.estimates)
    assert all(e.monthly.low <= e.monthly.base <= e.monthly.high for e in report.estimates)
    summary = cost_summary(report)
    assert summary["totals"]["one_time"]["base"] > 0
    assert summary["totals"]["monthly"]["base"] > 0
    assert len(summary["top_by_year1_base"]) >= 1

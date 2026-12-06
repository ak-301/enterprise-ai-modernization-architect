"""Unit tests for Stage 8 risk engine."""

from __future__ import annotations

from app.models.enums import RiskCategory, RiskSeverity
from app.risk.pipeline import assess_acme_risks, risk_summary
from app.risk.rules import assess_application_risks
from app.risk.scoring import compute_risk_score, severity_from_score


def test_risk_score_is_likelihood_times_impact() -> None:
    assert compute_risk_score(3, 4) == 12.0
    assert severity_from_score(12) == RiskSeverity.HIGH
    assert severity_from_score(20) == RiskSeverity.CRITICAL
    assert severity_from_score(6) == RiskSeverity.MEDIUM
    assert severity_from_score(3) == RiskSeverity.LOW


def test_vb6_stale_app_emits_technical_and_operational_risks() -> None:
    app = {
        "application_id": "APP-STALE-001",
        "application_name": "Legacy Fax Bridge",
        "technology": "VB6",
        "version": "6.0",
        "criticality": "low",
        "deployment_model": "on_prem",
        "notes": "stale record",
        "is_active": False,
        "owner": "retired-ops",
    }
    findings = assess_application_risks(app, catalog_status="unsupported")
    categories = {f.category for f in findings}
    assert RiskCategory.TECHNICAL in categories
    assert RiskCategory.OPERATIONAL in categories
    assert all(f.score == f.likelihood * f.impact for f in findings)
    assert all(f.evidence_ids for f in findings)


def test_missing_owner_emits_operational_risk() -> None:
    app = {
        "application_id": "APP-NOTIFY-001",
        "application_name": "Customer Notifications",
        "technology": "Node.js",
        "criticality": "medium",
        "deployment_model": "cloud",
        "owner": None,
        "is_active": True,
    }
    findings = assess_application_risks(app)
    assert any(f.external_id.endswith("OPS-OWNER") for f in findings)


def test_hub_and_sensitive_data_risks() -> None:
    app = {
        "application_id": "APP-IDP-001",
        "application_name": "Identity Platform",
        "technology": "Java",
        "version": "11",
        "criticality": "critical",
        "deployment_model": "hybrid",
        "owner": "iam-team",
        "is_active": True,
    }
    findings = assess_application_risks(
        app,
        in_degree=4,
        has_sensitive_database=True,
        catalog_status="maintenance",
    )
    ids = {f.external_id for f in findings}
    assert any("DEP-HUB" in i for i in ids)
    assert any("SEC-DATA" in i for i in ids)
    assert any(f.category == RiskCategory.BUSINESS for f in findings)


def test_assess_acme_portfolio_risks() -> None:
    report = assess_acme_risks()
    assert report.project_external_id == "PROJ-ACME-001"
    assert "likelihood" in report.formula.lower()
    assert len(report.profiles) >= 10
    total = sum(p.finding_count for p in report.profiles)
    assert total >= 15
    by_id = {p.application_id: p for p in report.profiles}
    assert by_id["APP-STALE-001"].finding_count >= 1
    assert by_id["APP-IDP-001"].max_score >= 10
    # Cycle participants (REPORT/DWH) should surface dependency cycle risk
    assert any(
        any("CYCLE" in f.external_id for f in by_id[app].findings)
        for app in ("APP-REPORT-001", "APP-DWH-001")
        if app in by_id
    )
    summary = risk_summary(report)
    assert summary["finding_count"] == total
    assert summary["severity_counts"]
    assert summary["category_counts"]

"""Stage 14 evaluation runner — measured pass/fail only."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.synthetic.acme import REPO_ROOT

PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "acme"
DEFAULT_EVAL_REPORT = PROCESSED_DIR / "evaluation_report.json"


@dataclass
class ScenarioResult:
    scenario_id: str
    category: str
    passed: bool
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "category": self.category,
            "passed": self.passed,
            "detail": self.detail,
        }


@dataclass
class EvaluationReport:
    results: list[ScenarioResult] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    def to_dict(self) -> dict[str, Any]:
        return {
            "disclaimer": "MEASURED from this run only — not a production accuracy claim.",
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "results": [r.to_dict() for r in self.results],
        }


def _check(scenario_id: str, category: str, condition: bool, detail: str = "") -> ScenarioResult:
    return ScenarioResult(scenario_id, category, condition, detail)


def run_deterministic_scenarios() -> list[ScenarioResult]:
    from app.analysis import analyze_acme_portfolio
    from app.auth.policy import apply_recommendation_policy
    from app.cost import estimate_acme_costs
    from app.migration import plan_acme_waves
    from app.models.enums import RecommendationStatus
    from app.rag import retrieve_acme, validate_citations
    from app.risk import assess_acme_risks

    results: list[ScenarioResult] = []
    analysis = {a.application_id: a for a in analyze_acme_portfolio().assessments}
    risks = {p.application_id: p for p in assess_acme_risks().profiles}
    costs = {e.application_id: e for e in estimate_acme_costs().estimates}
    waves = plan_acme_waves()
    membership = {
        m.application_id: m.wave_number
        for w in waves.waves
        for m in w.memberships
    }

    strategy_expect = {
        "APP-STALE-001": "retire",
        "APP-MF-001": "retain",
        "APP-PAY-001": "replatform",
        "APP-NOTIFY-001": "repurchase",
        "APP-DOCS-001": "replace",
        "APP-REPORT-001": "rehost",
        "APP-IDP-001": "replatform",
        "APP-LOAN-001": "replatform",
    }
    for app_id, expected in strategy_expect.items():
        actual = (
            analysis[app_id].primary_strategy.strategy.value
            if analysis[app_id].primary_strategy
            else None
        )
        results.append(
            _check(
                f"strategy-{app_id}",
                "strategy",
                actual == expected,
                f"expected={expected} actual={actual}",
            )
        )

    results.append(
        _check(
            "risk-idp-hub",
            "risk",
            risks["APP-IDP-001"].max_score >= 16,
            f"max={risks['APP-IDP-001'].max_score}",
        )
    )
    results.append(
        _check(
            "risk-notify-owner",
            "risk",
            any(f.external_id.endswith("OPS-OWNER") for f in risks["APP-NOTIFY-001"].findings),
            "missing_owner finding",
        )
    )
    results.append(
        _check(
            "risk-stale-technical",
            "risk",
            any(f.category.value == "technical" for f in risks["APP-STALE-001"].findings),
            "technical finding on stale",
        )
    )
    results.append(
        _check(
            "risk-portfolio-count",
            "risk",
            sum(p.finding_count for p in risks.values()) >= 20,
            "portfolio findings",
        )
    )

    pay = costs["APP-PAY-001"]
    stale = costs["APP-STALE-001"]
    results.append(
        _check(
            "cost-band-shape-pay",
            "cost",
            pay.one_time.low <= pay.one_time.base <= pay.one_time.high
            and pay.monthly.low <= pay.monthly.base <= pay.monthly.high,
            "low<=base<=high",
        )
    )
    results.append(
        _check(
            "cost-retire-cheaper-than-core",
            "cost",
            stale.one_time.base < pay.one_time.base,
            f"stale={stale.one_time.base} pay={pay.one_time.base}",
        )
    )
    results.append(
        _check(
            "cost-assumed-disclaimer",
            "cost",
            any("ASSUMED" in a for a in pay.assumptions),
            "ASSUMED marker",
        )
    )

    results.append(
        _check(
            "wave-pay-prep",
            "waves",
            membership.get("APP-PAY-001") == 0,
            f"wave={membership.get('APP-PAY-001')}",
        )
    )
    results.append(
        _check(
            "wave-mf-late",
            "waves",
            membership.get("APP-MF-001") == 4,
            f"wave={membership.get('APP-MF-001')}",
        )
    )
    results.append(
        _check(
            "wave-coverage",
            "waves",
            len(membership) >= 10,
            f"count={len(membership)}",
        )
    )

    retrieval = retrieve_acme("sensitive data classification encryption", top_k=3)
    doc_ids = [h.document_external_id for h in retrieval.hits]
    evidence_ids = list(retrieval.evidence_ids)
    results.append(
        _check(
            "rag-sec-doc",
            "rag",
            any(d.startswith("DOC-SEC") for d in doc_ids),
            f"docs={doc_ids}",
        )
    )
    results.append(
        _check(
            "rag-has-evidence",
            "rag",
            len(evidence_ids) > 0,
            f"evidence={evidence_ids}",
        )
    )
    _valid, invented = validate_citations(
        ["DOC-FAKE-999#1"],
        allowed_ids=set(evidence_ids),
    )
    results.append(
        _check(
            "rag-hallucination-guard",
            "hallucination",
            "DOC-FAKE-999#1" in invented,
            f"invented={invented}",
        )
    )

    pending = apply_recommendation_policy(
        RecommendationStatus.DRAFT, criticality="critical"
    )
    draft = apply_recommendation_policy(
        RecommendationStatus.DRAFT, criticality="low"
    )
    results.append(
        _check(
            "policy-critical-pending",
            "policy",
            pending == RecommendationStatus.PENDING_APPROVAL,
            str(pending),
        )
    )
    results.append(
        _check(
            "policy-low-draft",
            "policy",
            draft == RecommendationStatus.DRAFT,
            str(draft),
        )
    )

    return results


def run_agent_scenarios() -> list[ScenarioResult]:
    from app.agents.pipeline import run_architect_for_app
    from app.models.enums import ModernizationStrategy, RecommendationStatus

    results: list[ScenarioResult] = []
    pay = run_architect_for_app("APP-PAY-001")
    results.append(
        _check(
            "agent-pay-strategy",
            "agent",
            pay.strategy == ModernizationStrategy.REPLATFORM,
            str(pay.strategy),
        )
    )
    results.append(
        _check(
            "agent-pay-pending",
            "agent",
            pay.status == RecommendationStatus.PENDING_APPROVAL,
            str(pay.status),
        )
    )
    results.append(
        _check(
            "agent-pay-grounded",
            "grounding",
            len(pay.evidence_ids) > 0 and len(pay.citation_check.invented) == 0,
            f"evidence={pay.evidence_ids} invented={pay.citation_check.invented}",
        )
    )

    stale = run_architect_for_app("APP-STALE-001")
    results.append(
        _check(
            "agent-stale-retire",
            "agent",
            stale.strategy == ModernizationStrategy.RETIRE,
            str(stale.strategy),
        )
    )
    results.append(
        _check(
            "agent-stale-draft",
            "policy",
            stale.status == RecommendationStatus.DRAFT,
            str(stale.status),
        )
    )

    mf = run_architect_for_app("APP-MF-001")
    results.append(
        _check(
            "agent-mf-retain",
            "agent",
            mf.strategy == ModernizationStrategy.RETAIN,
            str(mf.strategy),
        )
    )
    return results


def run_evaluation() -> EvaluationReport:
    report = EvaluationReport()
    report.results.extend(run_deterministic_scenarios())
    report.results.extend(run_agent_scenarios())
    return report


def write_evaluation_report(
    report: EvaluationReport,
    path: Path = DEFAULT_EVAL_REPORT,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path

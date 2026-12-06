"""Typed results for Stage 8 risk analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.enums import RiskCategory, RiskSeverity


@dataclass(frozen=True)
class RiskFinding:
    external_id: str
    application_id: str
    category: RiskCategory
    title: str
    description: str
    likelihood: int  # 1-5
    impact: int  # 1-5
    score: float  # likelihood * impact
    severity: RiskSeverity
    mitigation: str
    evidence_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "external_id": self.external_id,
            "application_id": self.application_id,
            "category": self.category.value,
            "title": self.title,
            "description": self.description,
            "likelihood": self.likelihood,
            "impact": self.impact,
            "score": self.score,
            "severity": self.severity.value,
            "mitigation": self.mitigation,
            "evidence_ids": list(self.evidence_ids),
        }


@dataclass
class ApplicationRiskProfile:
    application_id: str
    name: str
    criticality: str
    findings: list[RiskFinding] = field(default_factory=list)

    @property
    def max_score(self) -> float:
        return max((f.score for f in self.findings), default=0.0)

    @property
    def finding_count(self) -> int:
        return len(self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "application_id": self.application_id,
            "name": self.name,
            "criticality": self.criticality,
            "max_score": self.max_score,
            "finding_count": self.finding_count,
            "findings": [
                f.to_dict()
                for f in sorted(self.findings, key=lambda x: x.score, reverse=True)
            ],
        }


@dataclass
class PortfolioRiskReport:
    project_external_id: str
    formula: str
    profiles: list[ApplicationRiskProfile] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        ranked = sorted(self.profiles, key=lambda p: p.max_score, reverse=True)
        all_findings = [f for p in self.profiles for f in p.findings]
        by_severity: dict[str, int] = {}
        by_category: dict[str, int] = {}
        for finding in all_findings:
            by_severity[finding.severity.value] = by_severity.get(finding.severity.value, 0) + 1
            by_category[finding.category.value] = by_category.get(finding.category.value, 0) + 1
        return {
            "project_external_id": self.project_external_id,
            "formula": self.formula,
            "application_count": len(self.profiles),
            "finding_count": len(all_findings),
            "severity_counts": dict(sorted(by_severity.items())),
            "category_counts": dict(sorted(by_category.items())),
            "top_applications": [
                {
                    "application_id": p.application_id,
                    "name": p.name,
                    "max_score": p.max_score,
                    "finding_count": p.finding_count,
                }
                for p in ranked[:10]
            ],
            "profiles": [p.to_dict() for p in ranked],
        }

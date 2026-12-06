"""Typed results for Stage 7 modernization analysis."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from app.models.enums import ModernizationStrategy


@dataclass(frozen=True)
class FactorScore:
    name: str
    score: float  # 0-100
    weight: float
    rationale: str

    @property
    def weighted(self) -> float:
        return self.score * self.weight


@dataclass(frozen=True)
class StrategyCandidate:
    strategy: ModernizationStrategy
    confidence: float  # 0-1
    rationale: str
    evidence_ids: tuple[str, ...] = ()
    alternatives: tuple[str, ...] = ()


@dataclass
class ApplicationAssessment:
    application_id: str
    name: str
    criticality: str
    technology: str | None
    modernization_score: float  # 0-100 weighted pressure to modernize
    factors: list[FactorScore] = field(default_factory=list)
    primary_strategy: StrategyCandidate | None = None
    candidates: list[StrategyCandidate] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "application_id": self.application_id,
            "name": self.name,
            "criticality": self.criticality,
            "technology": self.technology,
            "modernization_score": round(self.modernization_score, 2),
            "factors": [asdict(f) for f in self.factors],
            "primary_strategy": (
                {
                    "strategy": self.primary_strategy.strategy.value,
                    "confidence": self.primary_strategy.confidence,
                    "rationale": self.primary_strategy.rationale,
                    "evidence_ids": list(self.primary_strategy.evidence_ids),
                    "alternatives": list(self.primary_strategy.alternatives),
                }
                if self.primary_strategy
                else None
            ),
            "candidates": [
                {
                    "strategy": c.strategy.value,
                    "confidence": c.confidence,
                    "rationale": c.rationale,
                    "evidence_ids": list(c.evidence_ids),
                    "alternatives": list(c.alternatives),
                }
                for c in self.candidates
            ],
        }


@dataclass
class PortfolioAnalysis:
    project_external_id: str
    assessments: list[ApplicationAssessment] = field(default_factory=list)
    weights: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ranked = sorted(
            self.assessments,
            key=lambda a: a.modernization_score,
            reverse=True,
        )
        return {
            "project_external_id": self.project_external_id,
            "application_count": len(self.assessments),
            "weights": self.weights,
            "top_by_score": [
                {
                    "application_id": a.application_id,
                    "name": a.name,
                    "modernization_score": round(a.modernization_score, 2),
                    "primary_strategy": (
                        a.primary_strategy.strategy.value if a.primary_strategy else None
                    ),
                }
                for a in ranked[:10]
            ],
            "assessments": [a.to_dict() for a in ranked],
        }

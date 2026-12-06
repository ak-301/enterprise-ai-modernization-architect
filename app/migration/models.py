"""Typed results for Stage 10 migration wave planning."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class WaveMembership:
    application_id: str
    name: str
    criticality: str
    strategy: str
    wave_number: int
    rationale: str
    prerequisites: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    readiness: str = "ready"  # ready | blocked | deferred
    max_risk_score: float = 0.0
    effort_one_time_base: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "application_id": self.application_id,
            "name": self.name,
            "criticality": self.criticality,
            "strategy": self.strategy,
            "wave_number": self.wave_number,
            "rationale": self.rationale,
            "prerequisites": list(self.prerequisites),
            "blockers": list(self.blockers),
            "readiness": self.readiness,
            "max_risk_score": self.max_risk_score,
            "effort_one_time_base": round(self.effort_one_time_base, 2),
        }


@dataclass
class WavePlan:
    wave_number: int
    external_id: str
    name: str
    rationale: str
    memberships: list[WaveMembership] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "wave_number": self.wave_number,
            "external_id": self.external_id,
            "name": self.name,
            "rationale": self.rationale,
            "application_count": len(self.memberships),
            "memberships": [m.to_dict() for m in self.memberships],
        }


@dataclass
class PortfolioWavePlan:
    project_external_id: str
    waves: list[WavePlan] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_external_id": self.project_external_id,
            "wave_count": len(self.waves),
            "application_count": sum(len(w.memberships) for w in self.waves),
            "waves": [w.to_dict() for w in sorted(self.waves, key=lambda x: x.wave_number)],
        }

"""Typed results for Stage 9 cost analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CostBand:
    """Low / base / high amounts for one category line."""

    low: float
    base: float
    high: float

    def to_dict(self) -> dict[str, float]:
        return {
            "low": round(self.low, 2),
            "base": round(self.base, 2),
            "high": round(self.high, 2),
        }


@dataclass(frozen=True)
class CategoryLine:
    category: str
    cadence: str  # "one_time" | "monthly"
    band: CostBand

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "cadence": self.cadence,
            **self.band.to_dict(),
        }


@dataclass
class ApplicationCostEstimate:
    application_id: str
    name: str
    criticality: str
    strategy: str
    currency: str
    one_time: CostBand
    monthly: CostBand
    confidence: float
    assumptions: list[str] = field(default_factory=list)
    categories: list[CategoryLine] = field(default_factory=list)
    size_units: float = 1.0
    external_id: str = ""

    def __post_init__(self) -> None:
        if not self.external_id:
            self.external_id = f"COST-{self.application_id}"

    def assumptions_text(self) -> str:
        return "\n".join(self.assumptions)

    def breakdown_json(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "size_units": round(self.size_units, 3),
            "confidence": round(self.confidence, 3),
            "categories": [c.to_dict() for c in self.categories],
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "external_id": self.external_id,
            "application_id": self.application_id,
            "name": self.name,
            "criticality": self.criticality,
            "strategy": self.strategy,
            "currency": self.currency,
            "one_time": self.one_time.to_dict(),
            "monthly": self.monthly.to_dict(),
            "confidence": round(self.confidence, 3),
            "size_units": round(self.size_units, 3),
            "assumptions": list(self.assumptions),
            "categories": [c.to_dict() for c in self.categories],
        }


@dataclass
class PortfolioCostReport:
    project_external_id: str
    disclaimer: str
    estimates: list[ApplicationCostEstimate] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        ranked = sorted(
            self.estimates,
            key=lambda e: e.one_time.base + e.monthly.base * 12,
            reverse=True,
        )
        return {
            "project_external_id": self.project_external_id,
            "disclaimer": self.disclaimer,
            "application_count": len(self.estimates),
            "currency": ranked[0].currency if ranked else "USD",
            "totals": {
                "one_time": _sum_band(ranked, one_time=True),
                "monthly": _sum_band(ranked, one_time=False),
            },
            "top_by_year1_base": [
                {
                    "application_id": e.application_id,
                    "name": e.name,
                    "strategy": e.strategy,
                    "year1_base": round(e.one_time.base + e.monthly.base * 12, 2),
                    "one_time_base": round(e.one_time.base, 2),
                    "monthly_base": round(e.monthly.base, 2),
                }
                for e in ranked[:10]
            ],
            "estimates": [e.to_dict() for e in ranked],
        }


def _sum_band(
    estimates: list[ApplicationCostEstimate],
    *,
    one_time: bool,
) -> dict[str, float]:
    low = base = high = 0.0
    for e in estimates:
        band = e.one_time if one_time else e.monthly
        low += band.low
        base += band.base
        high += band.high
    return {"low": round(low, 2), "base": round(base, 2), "high": round(high, 2)}

"""Deterministic risk scoring: score = likelihood x impact."""

from __future__ import annotations

from app.models.enums import RiskSeverity

# Documented Stage 8 formula (interview-defensible).
RISK_FORMULA = "score = likelihood * impact (each on 1-5 integer scale)"


def compute_risk_score(likelihood: int, impact: int) -> float:
    if not 1 <= likelihood <= 5:
        raise ValueError(f"likelihood must be 1-5, got {likelihood}")
    if not 1 <= impact <= 5:
        raise ValueError(f"impact must be 1-5, got {impact}")
    return float(likelihood * impact)


def severity_from_score(score: float) -> RiskSeverity:
    """Map 1-25 product scores to severity bands."""
    if score >= 16:
        return RiskSeverity.CRITICAL
    if score >= 10:
        return RiskSeverity.HIGH
    if score >= 5:
        return RiskSeverity.MEDIUM
    return RiskSeverity.LOW

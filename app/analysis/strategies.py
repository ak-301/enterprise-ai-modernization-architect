"""Deterministic 6R (+ Replace) strategy candidate selection."""

from __future__ import annotations

from typing import Any

from app.analysis.models import FactorScore, StrategyCandidate
from app.models.enums import ModernizationStrategy

# Policy evidence hooks (synthetic Stage 3/6 docs) — not LLM inventions.
_EV_MIG = ("DOC-MIG-008#1",)
_EV_SEC = ("DOC-SEC-014#1",)
_EV_CLOUD = ("DOC-CLOUD-001#1",)
_EV_OPS = ("DOC-OPS-003#1",)


def _factor_map(factors: list[FactorScore]) -> dict[str, FactorScore]:
    return {f.name: f for f in factors}


def propose_strategies(
    app: dict[str, Any],
    *,
    modernization_score: float,
    factors: list[FactorScore],
    in_degree: int = 0,
) -> list[StrategyCandidate]:
    """Return ordered strategy candidates (primary first).

    Rules are explicit and testable — the LLM must not invent the ranking.
    """
    fmap = _factor_map(factors)
    tech = str(app.get("technology") or "").lower()
    notes = str(app.get("notes") or "").lower()
    criticality = str(app.get("criticality") or "medium").lower()
    deployment = str(app.get("deployment_model") or "").lower()
    is_active = bool(app.get("is_active", True))
    lifecycle = fmap.get("tech_lifecycle")
    complexity = fmap.get("complexity")
    readiness_gap = fmap.get("cloud_readiness_gap")

    candidates: list[StrategyCandidate] = []

    # 1) Retire stale / inactive residue
    if (
        ((not is_active) or "stale" in notes or "retired" in notes)
        and criticality in {"low", "medium"}
    ):
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.RETIRE,
                confidence=0.9,
                rationale="Stale/retired inventory signals with low/medium criticality",
                evidence_ids=_EV_OPS + _EV_MIG,
                alternatives=(ModernizationStrategy.RETAIN.value,),
            )
        )

    # 2) Retain mainframe adapter for now when highly critical + coupled
    if deployment == "mainframe" and criticality == "critical" and in_degree >= 1:
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.RETAIN,
                confidence=0.7,
                rationale=(
                    "Critical mainframe adapter — retain while dependencies are mapped; "
                    "do not force early rehost"
                ),
                evidence_ids=_EV_MIG + _EV_SEC,
                alternatives=(
                    ModernizationStrategy.REPLATFORM.value,
                    ModernizationStrategy.REPLACE.value,
                ),
            )
        )

    # 3) Replace unsupported stacks that still appear business-owned
    #    (skip when we already chose retain for critical mainframe)
    replace_signal = tech == "vb6" or (
        lifecycle is not None
        and lifecycle.score >= 95
        and criticality != "low"
        and deployment != "mainframe"
    )
    if replace_signal and not any(
        c.strategy
        in {ModernizationStrategy.RETIRE, ModernizationStrategy.RETAIN}
        for c in candidates
    ):
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.REPLACE,
                confidence=0.85,
                rationale=(
                    "Unsupported/end-of-support runtime needs successor, "
                    "not lift-and-shift"
                ),
                evidence_ids=_EV_MIG,
                alternatives=(
                    ModernizationStrategy.REFACTOR.value,
                    ModernizationStrategy.RETIRE.value,
                ),
            )
        )

    # 4) Refactor highly complex + critical/high apps
    if (
        complexity
        and complexity.score >= 40
        and criticality in {"critical", "high"}
        and modernization_score >= 55
        and deployment != "mainframe"
    ):
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.REFACTOR,
                confidence=0.75,
                rationale="High complexity and criticality warrant deeper architecture change",
                evidence_ids=_EV_MIG + _EV_CLOUD,
                alternatives=(
                    ModernizationStrategy.REPLATFORM.value,
                    ModernizationStrategy.REHOST.value,
                ),
            )
        )

    # 5) Replatform moderate cloud-gap systems (payments-style paths)
    if (
        readiness_gap
        and readiness_gap.score >= 40
        and deployment in {"on_prem", "hybrid"}
        and criticality in {"critical", "high"}
        and not any(c.strategy == ModernizationStrategy.REFACTOR for c in candidates)
        and deployment != "mainframe"
    ):
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.REPLATFORM,
                confidence=0.72,
                rationale="On-prem/hybrid critical path — prefer replatform over blind rehost",
                evidence_ids=_EV_MIG + _EV_CLOUD + _EV_SEC,
                alternatives=(
                    ModernizationStrategy.REFACTOR.value,
                    ModernizationStrategy.REHOST.value,
                ),
            )
        )

    # 6) Rehost low-coupling / lower complexity utilities
    if (
        modernization_score < 60
        and in_degree <= 1
        and (complexity is None or complexity.score < 35)
        and deployment in {"on_prem", "hybrid"}
        and criticality in {"low", "medium"}
    ):
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.REHOST,
                confidence=0.68,
                rationale="Lower coupling/complexity — rehost is acceptable for utilities",
                evidence_ids=_EV_MIG + _EV_CLOUD,
                alternatives=(ModernizationStrategy.REPLATFORM.value,),
            )
        )

    # 7) Repurchase commodity notification-style apps already in cloud
    name = str(app.get("application_name") or "").lower()
    if "notification" in name and deployment == "cloud":
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.REPURCHASE,
                confidence=0.55,
                rationale="Commodity notification capability may fit SaaS repurchase evaluation",
                evidence_ids=_EV_CLOUD,
                alternatives=(
                    ModernizationStrategy.RETAIN.value,
                    ModernizationStrategy.REPLATFORM.value,
                ),
            )
        )

    # 8) Default retain if already cloud and low pressure
    if deployment == "cloud" and modernization_score < 45 and not candidates:
        candidates.append(
            StrategyCandidate(
                strategy=ModernizationStrategy.RETAIN,
                confidence=0.65,
                rationale="Already cloud-hosted with low modernization pressure",
                evidence_ids=_EV_CLOUD,
                alternatives=(ModernizationStrategy.REPLATFORM.value,),
            )
        )

    # 9) Fallback by score bands
    if not candidates:
        if modernization_score >= 70:
            strategy = ModernizationStrategy.REFACTOR
            conf = 0.6
            why = "High modernization pressure without a more specific rule match"
            alts = (ModernizationStrategy.REPLATFORM.value,)
        elif modernization_score >= 45:
            strategy = ModernizationStrategy.REPLATFORM
            conf = 0.58
            why = "Moderate modernization pressure — default replatform candidate"
            alts = (
                ModernizationStrategy.REHOST.value,
                ModernizationStrategy.REFACTOR.value,
            )
        else:
            strategy = ModernizationStrategy.RETAIN
            conf = 0.55
            why = "Low modernization pressure — retain pending new evidence"
            alts = (ModernizationStrategy.REHOST.value,)
        candidates.append(
            StrategyCandidate(
                strategy=strategy,
                confidence=conf,
                rationale=why,
                evidence_ids=_EV_MIG,
                alternatives=alts,
            )
        )

    # Deduplicate by strategy preserving order
    seen: set[ModernizationStrategy] = set()
    unique: list[StrategyCandidate] = []
    for cand in candidates:
        if cand.strategy in seen:
            continue
        seen.add(cand.strategy)
        unique.append(cand)
    return unique

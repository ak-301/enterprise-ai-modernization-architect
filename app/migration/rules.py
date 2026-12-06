"""Deterministic wave assignment rules (not LLM-owned)."""

from __future__ import annotations

from typing import Any

from app.migration.models import WaveMembership, WavePlan
from app.models.enums import ModernizationStrategy

WAVE_META: dict[int, tuple[str, str]] = {
    0: ("WAVE-0-PREP", "Discovery & foundation prep"),
    1: ("WAVE-1-LOW", "Low-risk retire / simple rehost"),
    2: ("WAVE-2-SUPPORT", "Supporting services"),
    3: ("WAVE-3-CORE", "Core business applications"),
    4: ("WAVE-4-LEGACY", "High-risk legacy / mainframe / cycles"),
}

WAVE_RATIONALE: dict[int, str] = {
    0: "Stabilize identity/hub foundations and clear blockers before cutovers.",
    1: "Remove residue and migrate low-coupling, low-criticality apps first.",
    2: "Move supporting services after prep hubs are ready.",
    3: "Migrate core money-path apps once prerequisites are satisfied.",
    4: "Defer complex legacy, cyclic, and mainframe adapters until last.",
}


def assign_wave_number(
    *,
    strategy: str,
    criticality: str,
    deployment: str,
    in_degree: int,
    out_degree: int,
    in_cycle: bool,
    max_risk_score: float,
    is_active: bool,
) -> tuple[int, str]:
    """Return (wave_number, rationale) for one application."""
    strategy = strategy.lower()
    criticality = criticality.lower()
    deployment = deployment.lower()
    hub = in_degree >= 3 or (in_degree + out_degree) >= 5

    if strategy == ModernizationStrategy.RETAIN.value and (
        deployment == "mainframe" or criticality == "critical"
    ):
        return 4, "Retain/mainframe or critical retain — late wave"

    if in_cycle or deployment == "mainframe" or max_risk_score >= 16:
        return 4, "Cycle, mainframe, or critical risk score — Wave 4"

    if strategy == ModernizationStrategy.RETIRE.value or (
        not is_active and criticality in {"low", "medium"}
    ):
        return 1, "Retire / inactive residue — Wave 1"

    if hub and criticality in {"high", "critical"}:
        return 0, "Dependency hub / foundation — Wave 0 prep"

    if strategy in {
        ModernizationStrategy.REPLACE.value,
        ModernizationStrategy.REFACTOR.value,
        ModernizationStrategy.REPURCHASE.value,
    } and criticality in {"high", "critical"}:
        return 4, "High-effort legacy transform — Wave 4"

    if criticality == "low" and strategy in {
        ModernizationStrategy.REHOST.value,
        ModernizationStrategy.REPLATFORM.value,
        ModernizationStrategy.RETIRE.value,
    }:
        return 1, "Low criticality simple move — Wave 1"

    if criticality in {"low", "medium"} and not hub:
        return 2, "Supporting / medium criticality — Wave 2"

    if criticality in {"high", "critical"}:
        return 3, "Core business application — Wave 3"

    return 2, "Default supporting placement — Wave 2"


def build_membership(
    app: dict[str, Any],
    *,
    strategy: str,
    in_degree: int,
    out_degree: int,
    in_cycle: bool,
    max_risk_score: float,
    effort_one_time_base: float,
    upstream_app_ids: list[str],
) -> WaveMembership:
    criticality = str(app.get("criticality") or "medium")
    deployment = str(app.get("deployment_model") or "")
    is_active = bool(app.get("is_active", True))
    wave_number, rationale = assign_wave_number(
        strategy=strategy,
        criticality=criticality,
        deployment=deployment,
        in_degree=in_degree,
        out_degree=out_degree,
        in_cycle=in_cycle,
        max_risk_score=max_risk_score,
        is_active=is_active,
    )

    blockers: list[str] = []
    if in_cycle:
        blockers.append("dependency_cycle")
    if not app.get("owner"):
        blockers.append("missing_owner")
    if criticality == "critical" and wave_number >= 3 and in_degree >= 2:
        blockers.append("critical_with_unresolved_upstreams")

    readiness = "blocked" if blockers else "ready"
    if wave_number == 4 and blockers:
        readiness = "deferred"

    return WaveMembership(
        application_id=str(app["application_id"]),
        name=str(app.get("application_name") or app.get("name") or ""),
        criticality=criticality,
        strategy=strategy,
        wave_number=wave_number,
        rationale=rationale,
        prerequisites=list(upstream_app_ids),
        blockers=blockers,
        readiness=readiness,
        max_risk_score=max_risk_score,
        effort_one_time_base=effort_one_time_base,
    )


def group_into_waves(memberships: list[WaveMembership]) -> list[WavePlan]:
    by_wave: dict[int, list[WaveMembership]] = {n: [] for n in range(5)}
    for m in memberships:
        by_wave.setdefault(m.wave_number, []).append(m)

    waves: list[WavePlan] = []
    for number in sorted(by_wave):
        if number not in WAVE_META:
            continue
        external_id, name = WAVE_META[number]
        members = sorted(by_wave[number], key=lambda x: (-x.max_risk_score, x.application_id))
        waves.append(
            WavePlan(
                wave_number=number,
                external_id=external_id,
                name=name,
                rationale=WAVE_RATIONALE[number],
                memberships=members,
            )
        )
    return waves

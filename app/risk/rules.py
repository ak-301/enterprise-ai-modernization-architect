"""Rule-based risk findings from inventory + graph signals."""

from __future__ import annotations

from typing import Any

from app.models.enums import RiskCategory
from app.risk.models import RiskFinding
from app.risk.scoring import compute_risk_score, severity_from_score

_EV_MIG = ("DOC-MIG-008#1",)
_EV_SEC = ("DOC-SEC-014#1",)
_EV_DR = ("DOC-DR-002#1",)
_EV_OPS = ("DOC-OPS-003#1",)
_EV_CLOUD = ("DOC-CLOUD-001#1",)


def _finding(
    *,
    external_id: str,
    application_id: str,
    category: RiskCategory,
    title: str,
    description: str,
    likelihood: int,
    impact: int,
    mitigation: str,
    evidence_ids: tuple[str, ...] = (),
) -> RiskFinding:
    score = compute_risk_score(likelihood, impact)
    return RiskFinding(
        external_id=external_id,
        application_id=application_id,
        category=category,
        title=title,
        description=description,
        likelihood=likelihood,
        impact=impact,
        score=score,
        severity=severity_from_score(score),
        mitigation=mitigation,
        evidence_ids=evidence_ids,
    )


def assess_application_risks(
    app: dict[str, Any],
    *,
    in_degree: int = 0,
    out_degree: int = 0,
    has_sensitive_database: bool = False,
    in_cycle: bool = False,
    catalog_status: str | None = None,
) -> list[RiskFinding]:
    """Emit zero or more deterministic risks for one application."""
    app_id = str(app["application_id"])
    tech = str(app.get("technology") or "").lower()
    notes = str(app.get("notes") or "").lower()
    criticality = str(app.get("criticality") or "medium").lower()
    deployment = str(app.get("deployment_model") or "").lower()
    owner = app.get("owner")
    version = str(app.get("version") or "")
    is_active = bool(app.get("is_active", True))
    status = (catalog_status or "").lower()
    findings: list[RiskFinding] = []

    # Technical: unsupported / EOS runtimes
    if tech == "vb6" or status in {"unsupported", "end_of_support"}:
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-TECH-EOS",
                application_id=app_id,
                category=RiskCategory.TECHNICAL,
                title="Unsupported or end-of-support runtime",
                description=(
                    f"Technology '{app.get('technology')}' status={status or 'unsupported'} "
                    "increases failure and security exposure during migration."
                ),
                likelihood=4 if tech == "vb6" or status == "unsupported" else 3,
                impact=5 if criticality in {"critical", "high"} else 4,
                mitigation="Plan replace/retire or upgrade path before wave entry",
                evidence_ids=_EV_MIG,
            )
        )

    if tech == "cobol" or deployment == "mainframe":
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-TECH-MF",
                application_id=app_id,
                category=RiskCategory.MIGRATION_COMPLEXITY,
                title="Mainframe / COBOL migration complexity",
                description=(
                    "Mainframe adapter paths are high-complexity and easily underestimated."
                ),
                likelihood=3,
                impact=5 if criticality == "critical" else 4,
                mitigation="Retain near-term; isolate interfaces; sequence dependents carefully",
                evidence_ids=_EV_MIG + _EV_DR,
            )
        )

    if version == "not-a-semver":
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-TECH-VER",
                application_id=app_id,
                category=RiskCategory.TECHNICAL,
                title="Invalid version metadata",
                description=(
                    "Inventory version is not parseable; lifecycle risk is under-specified."
                ),
                likelihood=3,
                impact=2,
                mitigation="Repair CMDB version field before automated lifecycle decisions",
                evidence_ids=_EV_OPS,
            )
        )

    # Operational: ownership / staleness
    if owner is None or (isinstance(owner, str) and not str(owner).strip()):
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-OPS-OWNER",
                application_id=app_id,
                category=RiskCategory.OPERATIONAL,
                title="Missing application owner",
                description="No accountable owner increases change-management and rollback risk.",
                likelihood=4,
                impact=3 if criticality in {"critical", "high"} else 2,
                mitigation="Assign owning team before migration wave commitment",
                evidence_ids=_EV_OPS,
            )
        )

    if (not is_active) or "stale" in notes or "retired" in notes:
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-OPS-STALE",
                application_id=app_id,
                category=RiskCategory.OPERATIONAL,
                title="Stale or retired inventory residue",
                description=(
                    "Stale records can distort dependency and wave planning if treated as live."
                ),
                likelihood=3,
                impact=2 if criticality == "low" else 3,
                mitigation="Confirm retire decision; exclude from Wave 1 active cutovers",
                evidence_ids=_EV_OPS + _EV_MIG,
            )
        )

    # Dependency / graph
    if in_degree >= 3:
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-DEP-HUB",
                application_id=app_id,
                category=RiskCategory.DEPENDENCY,
                title="High inbound dependency hub",
                description=(
                    f"in_degree={in_degree} — many systems depend on this app; "
                    "early migration creates cascade risk."
                ),
                likelihood=4,
                impact=5 if criticality in {"critical", "high"} else 4,
                mitigation="Migrate dependents later; keep hub stable through early waves",
                evidence_ids=_EV_MIG + _EV_DR,
            )
        )
    elif in_degree >= 2 and criticality == "critical":
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-DEP-CRIT",
                application_id=app_id,
                category=RiskCategory.DEPENDENCY,
                title="Critical app with multiple dependents",
                description=f"Critical application with in_degree={in_degree}.",
                likelihood=3,
                impact=5,
                mitigation="Require architecture review before wave entry",
                evidence_ids=_EV_MIG,
            )
        )

    if out_degree >= 4:
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-DEP-FANOUT",
                application_id=app_id,
                category=RiskCategory.DEPENDENCY,
                title="High outbound dependency fan-out",
                description=(
                    f"out_degree={out_degree} increases integration test and cutover surface."
                ),
                likelihood=3,
                impact=3,
                mitigation="Map interface contracts; add integration test gates",
                evidence_ids=_EV_MIG,
            )
        )

    if in_cycle:
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-DEP-CYCLE",
                application_id=app_id,
                category=RiskCategory.DEPENDENCY,
                title="Participates in application dependency cycle",
                description="Circular dependencies complicate sequencing and rollback.",
                likelihood=4,
                impact=4,
                mitigation="Break cycle or migrate cycle members as a coordinated unit",
                evidence_ids=_EV_MIG,
            )
        )

    # Security / data
    if has_sensitive_database:
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-SEC-DATA",
                application_id=app_id,
                category=RiskCategory.SECURITY,
                title="Sensitive data store attached",
                description="Linked database marked contains_sensitive_data=true.",
                likelihood=3,
                impact=5 if criticality in {"critical", "high"} else 4,
                mitigation="Security review + encryption/audit controls before replatform",
                evidence_ids=_EV_SEC + _EV_MIG,
            )
        )
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-DATA-SENS",
                application_id=app_id,
                category=RiskCategory.DATA,
                title="Data migration sensitivity",
                description="Sensitive data increases exfiltration and residency risk during move.",
                likelihood=3,
                impact=4,
                mitigation="Classify data; use controlled migration tooling and access reviews",
                evidence_ids=_EV_SEC,
            )
        )

    # Business / compliance for critical customer paths
    name = str(app.get("application_name") or "").lower()
    if criticality == "critical" and any(
        key in name for key in ("payment", "loan", "identity", "mainframe")
    ):
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-BIZ-CRIT",
                application_id=app_id,
                category=RiskCategory.BUSINESS,
                title="Critical customer / money-path system",
                description="Outage or failed cutover has direct business impact.",
                likelihood=3,
                impact=5,
                mitigation="Require executive sponsor + dry-run cutover + DR validation",
                evidence_ids=_EV_DR + _EV_MIG,
            )
        )

    if criticality == "critical" and deployment in {"on_prem", "hybrid", "mainframe"}:
        findings.append(
            _finding(
                external_id=f"RSK-{app_id}-CMP-AUDIT",
                application_id=app_id,
                category=RiskCategory.COMPLIANCE,
                title="Audit logging continuity during migration",
                description=(
                    "Critical on-prem/hybrid systems must preserve audit trails across cutover."
                ),
                likelihood=3,
                impact=4,
                mitigation="Prove audit pipeline parity in landing zone before go-live",
                evidence_ids=_EV_SEC + _EV_CLOUD,
            )
        )

    return findings

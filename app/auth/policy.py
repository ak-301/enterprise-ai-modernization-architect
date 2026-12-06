"""Governance policy loader (``config/policies/modernization.yaml``).

SIMULATED governance rules for demos — not an enterprise IAM / policy engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.models.enums import RecommendationStatus
from app.synthetic.acme import REPO_ROOT

DEFAULT_POLICY_PATH = REPO_ROOT / "config" / "policies" / "modernization.yaml"


@dataclass(frozen=True)
class ModernizationPolicy:
    permissions: dict[str, tuple[str, ...]] = field(default_factory=dict)
    default_status: RecommendationStatus = RecommendationStatus.DRAFT
    pending_approval_criticalities: tuple[str, ...] = ("critical",)
    decidable_statuses: tuple[RecommendationStatus, ...] = (
        RecommendationStatus.DRAFT,
        RecommendationStatus.PENDING_APPROVAL,
    )

    def roles_for(self, action: str) -> tuple[str, ...]:
        return self.permissions.get(action, ())


def parse_policy(raw: dict[str, Any]) -> ModernizationPolicy:
    rec = raw.get("recommendation") or {}
    decidable = rec.get("decidable_statuses", ["draft", "pending_approval"])
    return ModernizationPolicy(
        permissions={
            str(action): tuple(str(r) for r in roles)
            for action, roles in (raw.get("permissions") or {}).items()
        },
        default_status=RecommendationStatus(rec.get("default_status", "draft")),
        pending_approval_criticalities=tuple(
            str(c).lower() for c in rec.get("pending_approval_criticalities", ["critical"])
        ),
        decidable_statuses=tuple(RecommendationStatus(s) for s in decidable),
    )


@lru_cache(maxsize=4)
def _load_policy_cached(path: str) -> ModernizationPolicy:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return parse_policy(raw)


def load_policy(path: Path | None = None) -> ModernizationPolicy:
    return _load_policy_cached(str(path or DEFAULT_POLICY_PATH))


def apply_recommendation_policy(
    status: RecommendationStatus,
    *,
    criticality: str | None = None,
    policy: ModernizationPolicy | None = None,
) -> RecommendationStatus:
    """Return the governed status: draft + critical application → PENDING_APPROVAL."""
    rules = policy or load_policy()
    if status != RecommendationStatus.DRAFT:
        return status
    if criticality and criticality.lower() in rules.pending_approval_criticalities:
        return RecommendationStatus.PENDING_APPROVAL
    return status

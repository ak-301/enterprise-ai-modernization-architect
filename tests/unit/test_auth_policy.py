"""Unit tests for Stage 12 simulated roles + policy (no DB)."""

from __future__ import annotations

import pytest
from app.auth import (
    AuthError,
    PermissionDeniedError,
    Role,
    apply_recommendation_policy,
    check_permission,
    check_role,
    get_role_from_headers,
    load_policy,
)
from app.auth.policy import DEFAULT_POLICY_PATH, parse_policy
from app.models.enums import RecommendationStatus


def test_policy_file_exists_and_declares_rules() -> None:
    assert DEFAULT_POLICY_PATH.exists()
    policy = load_policy()
    assert policy.pending_approval_criticalities == ("critical",)
    assert policy.roles_for("approve") == ("architect",)
    assert policy.roles_for("reject") == ("architect",)
    assert "analyst" in policy.roles_for("recommend")
    assert "viewer" not in policy.roles_for("recommend")


def test_missing_role_header_defaults_to_viewer() -> None:
    assert get_role_from_headers({}, api_key="") == Role.VIEWER


@pytest.mark.parametrize("raw", ["viewer", "ANALYST", " architect "])
def test_role_header_is_case_insensitive(raw: str) -> None:
    assert get_role_from_headers({"x-role": raw}, api_key="") == Role(raw.strip().lower())


def test_unknown_role_rejected() -> None:
    with pytest.raises(AuthError):
        get_role_from_headers({"X-Role": "admin"}, api_key="")


def test_api_key_enforced_only_when_configured() -> None:
    assert get_role_from_headers({"X-Role": "analyst"}, api_key="") == Role.ANALYST
    with pytest.raises(AuthError):
        get_role_from_headers({"X-Role": "analyst"}, api_key="s3cret")
    with pytest.raises(AuthError):
        get_role_from_headers({"X-Role": "analyst", "X-API-Key": "wrong"}, api_key="s3cret")
    ok = get_role_from_headers({"X-Role": "architect", "x-api-key": "s3cret"}, api_key="s3cret")
    assert ok == Role.ARCHITECT


def test_check_role() -> None:
    check_role(Role.ARCHITECT, Role.ARCHITECT)
    check_role(Role.ANALYST, "analyst", "architect")
    with pytest.raises(PermissionDeniedError):
        check_role(Role.VIEWER, Role.ANALYST, Role.ARCHITECT)


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_only_architect_can_decide(action: str) -> None:
    check_permission(Role.ARCHITECT, action)
    for role in (Role.VIEWER, Role.ANALYST):
        with pytest.raises(PermissionDeniedError):
            check_permission(role, action)


def test_unknown_action_is_denied() -> None:
    with pytest.raises(PermissionDeniedError):
        check_permission(Role.ARCHITECT, "delete_everything")


def test_critical_applications_require_approval() -> None:
    draft = RecommendationStatus.DRAFT
    assert (
        apply_recommendation_policy(draft, criticality="critical")
        == RecommendationStatus.PENDING_APPROVAL
    )
    assert (
        apply_recommendation_policy(draft, criticality="CRITICAL")
        == RecommendationStatus.PENDING_APPROVAL
    )
    for level in ("high", "medium", "low", None):
        assert apply_recommendation_policy(draft, criticality=level) == draft


def test_policy_never_downgrades_decided_status() -> None:
    for status in (
        RecommendationStatus.APPROVED,
        RecommendationStatus.REJECTED,
        RecommendationStatus.PENDING_APPROVAL,
    ):
        assert apply_recommendation_policy(status, criticality="critical") == status


def test_parse_policy_custom_rules() -> None:
    policy = parse_policy(
        {
            "permissions": {"approve": ["architect", "analyst"]},
            "recommendation": {"pending_approval_criticalities": ["critical", "high"]},
        }
    )
    assert policy.roles_for("approve") == ("architect", "analyst")
    assert (
        apply_recommendation_policy(
            RecommendationStatus.DRAFT, criticality="high", policy=policy
        )
        == RecommendationStatus.PENDING_APPROVAL
    )

"""Stage 12 — simulated role-based approval governance.

**SIMULATED AUTH.** Roles (``viewer`` / ``analyst`` / ``architect``) are asserted by the
caller through the ``X-Role`` header; an optional ``X-API-Key`` is compared with
``AIMA_AUTH_API_KEY`` when configured. There is no identity provider, session, or token
signature, so this models *workflow governance* (who may approve) for demos only and must
be replaced by real SSO / OAuth before any production use.

Policy rules live in ``config/policies/modernization.yaml``.
"""

from app.auth.policy import (
    ModernizationPolicy,
    apply_recommendation_policy,
    load_policy,
)
from app.auth.roles import (
    AuthError,
    PermissionDeniedError,
    Principal,
    Role,
    check_permission,
    check_role,
    get_principal,
    get_role_from_headers,
    require_permission,
    require_role,
)
from app.auth.service import (
    InvalidTransitionError,
    RecommendationNotFoundError,
    approve_recommendation,
    get_recommendation,
    list_audit_events,
    record_audit_event,
    reject_recommendation,
)

__all__ = [
    "AuthError",
    "InvalidTransitionError",
    "ModernizationPolicy",
    "PermissionDeniedError",
    "Principal",
    "RecommendationNotFoundError",
    "Role",
    "apply_recommendation_policy",
    "approve_recommendation",
    "check_permission",
    "check_role",
    "get_principal",
    "get_recommendation",
    "get_role_from_headers",
    "list_audit_events",
    "load_policy",
    "record_audit_event",
    "reject_recommendation",
    "require_permission",
    "require_role",
]

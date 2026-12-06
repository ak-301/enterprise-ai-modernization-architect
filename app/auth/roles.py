"""Role resolution from request headers.

SIMULATED authentication: the caller *asserts* a role with ``X-Role``. There is no
identity provider, token, or signature — never use this model in production. An optional
``X-API-Key`` check runs only when ``AIMA_AUTH_API_KEY`` is configured.
"""

from __future__ import annotations

import hmac
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from app.auth.policy import load_policy
from app.config.settings import get_settings

ROLE_HEADER = "X-Role"
API_KEY_HEADER = "X-API-Key"
ACTOR_HEADER = "X-Actor"


class Role(StrEnum):
    VIEWER = "viewer"
    ANALYST = "analyst"
    ARCHITECT = "architect"


class AuthError(Exception):
    """Authentication failed (missing/invalid credentials) → HTTP 401."""


class PermissionDeniedError(Exception):
    """Authenticated role is not allowed to perform the action → HTTP 403."""


@dataclass(frozen=True)
class Principal:
    role: Role
    actor: str


def _header(headers: Mapping[str, str], name: str) -> str | None:
    lowered = name.lower()
    for key, value in headers.items():
        if key.lower() == lowered:
            return value
    return None


def get_role_from_headers(
    headers: Mapping[str, str],
    *,
    api_key: str | None = None,
) -> Role:
    """Resolve the simulated role; missing ``X-Role`` defaults to ``viewer``.

    ``api_key`` defaults to ``settings.auth_api_key``; when non-empty, ``X-API-Key``
    must match it.
    """
    expected = get_settings().auth_api_key if api_key is None else api_key
    if expected:
        supplied = _header(headers, API_KEY_HEADER) or ""
        if not hmac.compare_digest(supplied.encode(), expected.encode()):
            raise AuthError("Invalid or missing X-API-Key")

    raw = _header(headers, ROLE_HEADER)
    if raw is None or not raw.strip():
        return Role.VIEWER
    try:
        return Role(raw.strip().lower())
    except ValueError as exc:
        valid = ", ".join(r.value for r in Role)
        raise AuthError(f"Unknown role {raw!r}; expected one of: {valid}") from exc


def actor_from_headers(headers: Mapping[str, str], role: Role) -> str:
    actor = _header(headers, ACTOR_HEADER)
    return actor.strip() if actor and actor.strip() else f"{role.value}@simulated"


def check_role(role: Role, *allowed: Role | str) -> None:
    """Raise :class:`PermissionDeniedError` unless ``role`` is one of ``allowed``."""
    names = {Role(a).value for a in allowed}
    if role.value not in names:
        raise PermissionDeniedError(
            f"Role {role.value!r} not permitted; requires one of: {', '.join(sorted(names))}"
        )


def check_permission(role: Role, action: str) -> None:
    """Check ``role`` against the policy YAML permissions for ``action``."""
    allowed = load_policy().roles_for(action)
    if not allowed:
        raise PermissionDeniedError(f"No roles are permitted to perform {action!r}")
    check_role(role, *allowed)


def get_principal(
    x_role: str | None = Header(default=None, alias=ROLE_HEADER),
    x_api_key: str | None = Header(default=None, alias=API_KEY_HEADER),
    x_actor: str | None = Header(default=None, alias=ACTOR_HEADER),
) -> Principal:
    """FastAPI dependency: resolve the simulated principal from headers."""
    headers: dict[str, str] = {}
    if x_role is not None:
        headers[ROLE_HEADER] = x_role
    if x_api_key is not None:
        headers[API_KEY_HEADER] = x_api_key
    if x_actor is not None:
        headers[ACTOR_HEADER] = x_actor
    try:
        role = get_role_from_headers(headers)
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
        ) from exc
    return Principal(role=role, actor=actor_from_headers(headers, role))


PrincipalDep = Annotated[Principal, Depends(get_principal)]


def require_role(*allowed: Role | str) -> Callable[[Principal], Principal]:
    """Dependency factory: allow only the listed roles."""

    def dependency(principal: PrincipalDep) -> Principal:
        try:
            check_role(principal.role, *allowed)
        except PermissionDeniedError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        return principal

    return dependency


def require_permission(action: str) -> Callable[[Principal], Principal]:
    """Dependency factory: allow roles listed for ``action`` in the policy YAML."""

    def dependency(principal: PrincipalDep) -> Principal:
        try:
            check_permission(principal.role, action)
        except PermissionDeniedError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        return principal

    return dependency

from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.rate_limiter import KeyedRateLimiter
from app.core.rbac import (
    PERM_ANALYTICS_RUN,
    PERM_EXPORT_RUN,
    PERM_PORTFOLIO_ARCHIVE,
    PERM_PORTFOLIO_READ,
    PERM_PORTFOLIO_WRITE,
    PERM_POSITION_WRITE,
)
from app.core.security import TokenPayloadError, decode_token
from app.db.session import get_db
from app.models.user import Role, User

__all__ = ["get_db", "get_current_user", "require_permission", "enforce_rate_limit"]

_bearer_scheme = HTTPBearer(auto_error=False)

_auth_rate_limiter = KeyedRateLimiter(capacity=10, refill_per_second=10 / 60)
_refresh_rate_limiter = KeyedRateLimiter(capacity=5, refill_per_second=5 / 60)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except TokenPayloadError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Malformed token subject") from exc

    user = db.query(User).filter(User.id == user_id).one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
    return user


def require_permission(permission: str):
    def _dependency(
        current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
    ) -> User:
        role = db.query(Role).filter(Role.id == current_user.role_id).one_or_none()
        if role is None or not role.permissions.get(permission, False):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, f"Missing required permission: {permission}"
            )
        return current_user

    return _dependency


# Pre-built singletons for the permission checks used across route modules.
# Built once at import time rather than as `Depends(require_permission(X))`
# inline in each route signature — functionally identical (still evaluated
# once, at route-registration time) but keeps flake8-bugbear's B008 (function
# call in a mutable default) from firing on every route.
require_portfolio_read = require_permission(PERM_PORTFOLIO_READ)
require_portfolio_write = require_permission(PERM_PORTFOLIO_WRITE)
require_portfolio_archive = require_permission(PERM_PORTFOLIO_ARCHIVE)
require_position_write = require_permission(PERM_POSITION_WRITE)
require_analytics_run = require_permission(PERM_ANALYTICS_RUN)
require_export_run = require_permission(PERM_EXPORT_RUN)


def enforce_rate_limit(request: Request, limiter: KeyedRateLimiter) -> None:
    client_key = request.client.host if request.client else "unknown"
    if not limiter.allow(client_key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Rate limit exceeded")


def enforce_auth_rate_limit(request: Request) -> None:
    enforce_rate_limit(request, _auth_rate_limiter)


def enforce_refresh_rate_limit(request: Request) -> None:
    enforce_rate_limit(request, _refresh_rate_limiter)


def reset_rate_limiters() -> None:
    """Test-only hook: the auth/refresh limiters are process-wide singletons
    (by design, so limits apply across requests within a worker process).
    Tests that hit /auth/login or /auth/refresh many times in one process
    must reset the buckets between cases to avoid order-dependent 429s.
    """
    global _auth_rate_limiter, _refresh_rate_limiter
    _auth_rate_limiter = KeyedRateLimiter(capacity=10, refill_per_second=10 / 60)
    _refresh_rate_limiter = KeyedRateLimiter(capacity=5, refill_per_second=5 / 60)

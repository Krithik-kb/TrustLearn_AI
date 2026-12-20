"""FastAPI authentication and RBAC dependencies."""

from dataclasses import dataclass
import hmac
from typing import Any, Dict

from fastapi import Depends, HTTPException, Request, status

from backend.auth.repository import get_active_session
from backend.auth.security import CSRF_HEADER_NAME, SESSION_COOKIE_NAME
from backend.db.seed import ensure_database_seeded


@dataclass(frozen=True)
class AuthenticatedSession:
    """Validated server-side session context attached to an authenticated request."""

    session_id: str
    csrf_token: str
    expires_at: str
    user: Dict[str, Any]


def get_current_session(request: Request) -> AuthenticatedSession:
    """Require a valid, non-expired, non-revoked HttpOnly session cookie."""
    ensure_database_seeded()
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    session_data = get_active_session(raw_token)
    if not session_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked session.",
        )

    return AuthenticatedSession(
        session_id=str(session_data["session_id"]),
        csrf_token=str(session_data["csrf_token"]),
        expires_at=str(session_data["expires_at"]),
        user=dict(session_data["user"]),
    )


def require_csrf(
    request: Request,
    session: AuthenticatedSession = Depends(get_current_session),
) -> AuthenticatedSession:
    """Enforce session-bound CSRF token validation on state-changing requests."""
    if request.method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
        provided = request.headers.get(CSRF_HEADER_NAME, "")
        if not provided or not hmac.compare_digest(provided, session.csrf_token):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing CSRF token.",
            )
    return session


def require_admin(
    session: AuthenticatedSession = Depends(get_current_session),
) -> AuthenticatedSession:
    """Require an authenticated admin user."""
    if session.user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return session


def enforce_student_access(session: AuthenticatedSession, target_student_id: str) -> None:
    """Allow admins or students accessing only their own student_id."""
    role = session.user.get("role")
    if role == "admin":
        return
    if role == "student" and session.user.get("student_id") == target_student_id.strip():
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access another student's records.",
    )

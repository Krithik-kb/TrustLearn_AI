"""Authentication endpoints: login, logout, and current session inspection."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from backend.auth.dependencies import AuthenticatedSession, get_current_session, require_csrf
from backend.auth.repository import authenticate_user, create_session, revoke_session
from backend.auth.security import (
    SESSION_COOKIE_NAME,
    get_cookie_samesite,
    get_session_ttl_minutes,
    is_cookie_secure,
)
from backend.db.seed import ensure_database_seeded
from backend.schemas.api_v1 import (
    AuthenticatedUserV1,
    AuthSessionResponseV1,
    LoginRequestV1,
    LogoutResponseV1,
)
from backend.utils.rate_limiter import get_client_ip, login_rate_limiter

router = APIRouter(prefix="/auth", tags=["Authentication (V1)"])


@router.post("/login", response_model=AuthSessionResponseV1)
def login_v1(
    payload: LoginRequestV1,
    request: Request,
    response: Response,
) -> AuthSessionResponseV1:
    """Authenticate user credentials and issue an HttpOnly server-managed session cookie."""
    client_ip = get_client_ip(request)
    login_key = f"{client_ip}:{(payload.username or '').strip().lower()}"
    login_rate_limiter.ensure_allowed(login_key)
    ensure_database_seeded()
    user = authenticate_user(payload.username, payload.password)
    if not user:
        login_rate_limiter.record(login_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    login_rate_limiter.clear_key(login_key)

    raw_token, session_info = create_session(user_id=user["user_id"])
    max_age = get_session_ttl_minutes() * 60

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite=get_cookie_samesite(),
        secure=is_cookie_secure(),
        max_age=max_age,
        path="/",
    )

    return AuthSessionResponseV1(
        user=AuthenticatedUserV1(
            user_id=user["user_id"],
            username=user["username"],
            email=user["email"],
            role=user["role"],
            student_id=user["student_id"],
        ),
        csrf_token=session_info["csrf_token"],
        expires_at=session_info["expires_at"],
    )


@router.post("/logout", response_model=LogoutResponseV1)
def logout_v1(
    request: Request,
    response: Response,
    _session: AuthenticatedSession = Depends(require_csrf),
) -> LogoutResponseV1:
    """Revoke the active server-side session and clear the HttpOnly session cookie."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    revoke_session(raw_token)
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        samesite=get_cookie_samesite(),
        secure=is_cookie_secure(),
    )
    return LogoutResponseV1(status="logged_out", message="Session terminated successfully.")


@router.get("/me", response_model=AuthSessionResponseV1)
def me_v1(session: AuthenticatedSession = Depends(get_current_session)) -> AuthSessionResponseV1:
    """Return the currently authenticated user profile and CSRF token."""
    user = session.user
    return AuthSessionResponseV1(
        user=AuthenticatedUserV1(
            user_id=user["user_id"],
            username=user["username"],
            email=user["email"],
            role=user["role"],
            student_id=user["student_id"],
        ),
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )

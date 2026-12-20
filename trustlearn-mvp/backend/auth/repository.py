"""SQLite repository for user accounts and server-managed sessions."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from typing import Any, Dict, Optional, Tuple, Union

from backend.auth.security import (
    generate_csrf_token,
    generate_session_token,
    get_session_ttl_minutes,
    hash_password,
    hash_session_token,
    verify_password,
)
from backend.db.connection import db_session
from backend.db.repositories import StudentNotFoundDBError

# Dummy PBKDF2 hash used for constant-time fallback when username does not exist
_DUMMY_HASH = "pbkdf2_sha256$310000$00000000000000000000000000000000$0000000000000000000000000000000000000000000000000000000000000000"


class DuplicateUserError(Exception):
    """Raised when username, email, or linked student_id already exists."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _row_to_user_dict(r: sqlite3.Row) -> Dict[str, Any]:
    return {
        "user_id": int(r["user_id"]),
        "username": r["username"],
        "email": r["email"],
        "role": r["role"],
        "student_id": r["student_id"],
        "is_active": bool(r["is_active"]),
    }


def create_user_account(
    username: str,
    email: str,
    password: str,
    role: str,
    student_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Provision a user account with PBKDF2-SHA256 password hashing."""
    clean_username = username.strip().lower()
    clean_email = email.strip().lower()
    clean_role = role.strip().lower()
    clean_student_id = student_id.strip() if student_id and student_id.strip() else None

    if not clean_username:
        raise ValueError("username must not be empty.")
    if not clean_email or "@" not in clean_email:
        raise ValueError("email must be a valid email address.")
    if clean_role not in {"student", "admin"}:
        raise ValueError("role must be 'student' or 'admin'.")
    if clean_role == "student" and not clean_student_id:
        raise ValueError("student_id is required when role is 'student'.")
    if clean_role == "admin" and clean_student_id is not None:
        raise ValueError("admin accounts must not be linked to a student_id.")

    pw_hash = hash_password(password)
    now_iso = _utc_now().isoformat()

    with db_session(db_path) as conn:
        if clean_student_id is not None:
            stu = conn.execute(
                "SELECT 1 FROM students WHERE student_id = ?;", (clean_student_id,)
            ).fetchone()
            if not stu:
                raise StudentNotFoundDBError(f"Student '{clean_student_id}' not found.")

        try:
            cursor = conn.execute(
                """
                INSERT INTO users (username, email, password_hash, role, student_id, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, 1, ?);
                """,
                (clean_username, clean_email, pw_hash, clean_role, clean_student_id, now_iso),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateUserError("A user with that username, email, or student_id already exists.") from exc

        row = conn.execute(
            "SELECT user_id, username, email, role, student_id, is_active FROM users WHERE user_id = ?;",
            (cursor.lastrowid,),
        ).fetchone()
    assert row is not None
    return _row_to_user_dict(row)


def authenticate_user(
    username_or_email: str,
    password: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Verify credentials and return sanitized user dict, or None on failure."""
    ident = (username_or_email or "").strip().lower()
    if not ident or not password:
        return None

    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT user_id, username, email, password_hash, role, student_id, is_active
            FROM users
            WHERE LOWER(username) = ? OR LOWER(email) = ?;
            """,
            (ident, ident),
        ).fetchone()

    if not row:
        verify_password(password, _DUMMY_HASH)
        return None
    if not bool(row["is_active"]):
        verify_password(password, str(row["password_hash"]))
        return None
    if not verify_password(password, str(row["password_hash"])):
        return None

    return _row_to_user_dict(row)


def create_session(
    user_id: int,
    ttl_minutes: Optional[int] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Create a server-managed session storing only the SHA-256 hash of the token."""
    raw_token = generate_session_token()
    session_id = hash_session_token(raw_token)
    csrf_token = generate_csrf_token()
    now = _utc_now()
    ttl = ttl_minutes if ttl_minutes is not None else get_session_ttl_minutes()
    expires_at = (now + timedelta(minutes=ttl)).isoformat()

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO user_sessions (session_id, user_id, csrf_token, expires_at, revoked_at, created_at)
            VALUES (?, ?, ?, ?, NULL, ?);
            """,
            (session_id, user_id, csrf_token, expires_at, now.isoformat()),
        )

    return raw_token, {
        "session_id": session_id,
        "csrf_token": csrf_token,
        "expires_at": expires_at,
    }


def get_active_session(
    raw_token: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Look up an active, non-expired, non-revoked session by raw token."""
    if not raw_token or not raw_token.strip():
        return None
    session_id = hash_session_token(raw_token.strip())

    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT s.session_id, s.csrf_token, s.expires_at, s.revoked_at,
                   u.user_id, u.username, u.email, u.role, u.student_id, u.is_active
            FROM user_sessions s
            JOIN users u ON u.user_id = s.user_id
            WHERE s.session_id = ?;
            """,
            (session_id,),
        ).fetchone()

    if not row:
        return None
    if row["revoked_at"] is not None or not bool(row["is_active"]):
        return None

    try:
        expires_dt = datetime.fromisoformat(str(row["expires_at"]))
        if expires_dt.tzinfo is None:
            expires_dt = expires_dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None

    if expires_dt <= _utc_now():
        return None

    return {
        "session_id": row["session_id"],
        "csrf_token": row["csrf_token"],
        "expires_at": row["expires_at"],
        "user": _row_to_user_dict(row),
    }


def revoke_session(raw_token: str, db_path: Optional[Union[str, Path]] = None) -> bool:
    """Invalidate a session immediately by setting revoked_at."""
    if not raw_token or not raw_token.strip():
        return False
    session_id = hash_session_token(raw_token.strip())
    now_iso = _utc_now().isoformat()
    with db_session(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE user_sessions
            SET revoked_at = ?
            WHERE session_id = ? AND revoked_at IS NULL;
            """,
            (now_iso, session_id),
        )
        return cursor.rowcount > 0

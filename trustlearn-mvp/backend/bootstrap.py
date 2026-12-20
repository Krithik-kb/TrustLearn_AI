"""Secure, idempotent startup bootstrap for the TrustLearn presentation account.

When TRUSTLEARN_BOOTSTRAP_DEMO_USER is explicitly enabled (1/true/yes), this module:
1. Validates TRUSTLEARN_USER_PASSWORD is set and non-empty (never logged).
2. Calls ensure_database_seeded() to initialize and seed the database.
3. Provisions the single presentation student account via create_user_account().
4. On DuplicateUserError, verifies the existing record matches username, email,
   student_id, role, and active status before allowing startup to proceed.
5. Starts Uvicorn (single worker) only after provisioning succeeds.
"""

import os
from pathlib import Path
import sys
from typing import Optional, Union

from backend.auth.repository import DuplicateUserError, create_user_account
from backend.db.connection import db_session
from backend.db.seed import ensure_database_seeded

BOOTSTRAP_ENABLE_ENV_VAR: str = "TRUSTLEARN_BOOTSTRAP_DEMO_USER"
BOOTSTRAP_PASSWORD_ENV_VAR: str = "TRUSTLEARN_USER_PASSWORD"

PRESENTATION_USERNAME: str = "stu001"
PRESENTATION_EMAIL: str = "stu001@gmail.com"
PRESENTATION_STUDENT_ID: str = "STU_001"
PRESENTATION_ROLE: str = "student"


def is_bootstrap_enabled() -> bool:
    """Return True only when presentation-account bootstrap is explicitly enabled."""
    return os.getenv(BOOTSTRAP_ENABLE_ENV_VAR, "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def _verify_existing_presentation_account(
    db_path: Optional[Union[str, Path]] = None,
) -> None:
    """Confirm any conflicting user record is the exact expected presentation account."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT username, email, role, student_id, is_active
            FROM users
            WHERE LOWER(username) = ? OR LOWER(email) = ? OR student_id = ?;
            """,
            (
                PRESENTATION_USERNAME.lower(),
                PRESENTATION_EMAIL.lower(),
                PRESENTATION_STUDENT_ID,
            ),
        ).fetchall()

    if len(rows) != 1:
        raise RuntimeError(
            "Bootstrap failed: multiple conflicting user records match the "
            "presentation account identifiers."
        )

    existing = rows[0]
    mismatches = []
    if str(existing["username"]).strip().lower() != PRESENTATION_USERNAME.lower():
        mismatches.append("username")
    if str(existing["email"]).strip().lower() != PRESENTATION_EMAIL.lower():
        mismatches.append("email")
    if existing["student_id"] != PRESENTATION_STUDENT_ID:
        mismatches.append("student_id")
    if str(existing["role"]).strip().lower() != PRESENTATION_ROLE:
        mismatches.append("role")
    if not bool(existing["is_active"]):
        mismatches.append("is_active")

    if mismatches:
        raise RuntimeError(
            "Bootstrap failed: existing conflicting account does not match the "
            f"expected presentation account ({', '.join(mismatches)} mismatch)."
        )


def bootstrap_presentation_account(
    db_path: Optional[Union[str, Path]] = None,
) -> str:
    """Idempotently provision the single presentation student account.

    Returns:
        "created" if newly provisioned, or "existing_verified" if the exact
        expected account already existed.
    """
    password = os.getenv(BOOTSTRAP_PASSWORD_ENV_VAR)
    if not password or not password.strip():
        raise RuntimeError(
            f"Bootstrap failed: {BOOTSTRAP_PASSWORD_ENV_VAR} environment variable "
            f"is required when {BOOTSTRAP_ENABLE_ENV_VAR} is enabled."
        )

    ensure_database_seeded(db_path=db_path)

    try:
        user = create_user_account(
            username=PRESENTATION_USERNAME,
            email=PRESENTATION_EMAIL,
            password=password,
            role=PRESENTATION_ROLE,
            student_id=PRESENTATION_STUDENT_ID,
            db_path=db_path,
        )
    except DuplicateUserError:
        _verify_existing_presentation_account(db_path=db_path)
        print(
            f"Bootstrap: presentation account '{PRESENTATION_USERNAME}' "
            f"(student_id={PRESENTATION_STUDENT_ID}, role={PRESENTATION_ROLE}) "
            "already exists and matches expected details; skipping.",
            flush=True,
        )
        return "existing_verified"

    print(
        f"Bootstrap: provisioned presentation account '{user['username']}' "
        f"(student_id={user['student_id']}, role={user['role']}).",
        flush=True,
    )
    return "created"


def _resolve_bind_config() -> tuple[str, int]:
    host = os.getenv("HOST", "0.0.0.0").strip() or "0.0.0.0"
    raw_port = os.getenv("PORT", "8000").strip() or "8000"
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise RuntimeError(f"Invalid PORT value: '{raw_port}'. Must be an integer.") from exc
    if port < 1 or port > 65535:
        raise RuntimeError(f"Invalid PORT value: {port}. Must be between 1 and 65535.")
    return host, port


def main() -> int:
    """Optionally bootstrap the presentation account, then start single-worker Uvicorn."""
    try:
        if is_bootstrap_enabled():
            bootstrap_presentation_account()
        host, port = _resolve_bind_config()
    except Exception as exc:
        print(f"Startup aborted: {exc}", file=sys.stderr, flush=True)
        return 1

    import uvicorn

    uvicorn.run("backend.main:app", host=host, port=port, workers=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

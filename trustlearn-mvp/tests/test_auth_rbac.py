"""Comprehensive tests for authentication, sessions, CSRF, and RBAC."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import DuplicateUserError, create_user_account
from backend.auth.security import SESSION_COOKIE_NAME, hash_password, hash_session_token, verify_password
from backend.db.config import SCHEMA_VERSION
from backend.db.connection import db_session
from backend.db.schema import get_schema_version
from backend.db.seed import seed_database
from backend.main import app


def _setup_auth_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "auth_test.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="stu001",
        email="stu001@example.edu",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        db_path=db_file,
    )
    create_user_account(
        username="stu002",
        email="stu002@example.edu",
        password="StudentPass#002",
        role="student",
        student_id="STU_002",
        db_path=db_file,
    )
    create_user_account(
        username="admin01",
        email="admin01@example.edu",
        password="AdminStrongPass#99",
        role="admin",
        db_path=db_file,
    )
    return db_file


def test_password_hashing_and_schema_v3(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = _setup_auth_db(tmp_path, monkeypatch)
    assert SCHEMA_VERSION >= 3
    assert get_schema_version(db_file) == SCHEMA_VERSION

    pw_hash = hash_password("SecureTest#2026")
    assert pw_hash.startswith("pbkdf2_sha256$310000$")
    assert "SecureTest#2026" not in pw_hash
    assert verify_password("SecureTest#2026", pw_hash)
    assert not verify_password("WrongPassword", pw_hash)

    with db_session(db_file) as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE username = 'stu001';").fetchone()
        assert row is not None
        assert row["password_hash"] != "StudentPass#001"
        assert row["password_hash"].startswith("pbkdf2_sha256$")

    with pytest.raises(DuplicateUserError):
        create_user_account(
            username="stu001",
            email="other@example.edu",
            password="AnotherPass#123",
            role="student",
            student_id="STU_003",
            db_path=db_file,
        )


def test_login_me_logout_and_token_invalidation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = _setup_auth_db(tmp_path, monkeypatch)
    client = TestClient(app)

    # Unauthenticated /me returns 401
    assert client.get("/api/v1/auth/me").status_code == 401

    # Invalid password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"username": "stu001", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login sets HttpOnly cookie and returns CSRF token
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "stu001", "password": "StudentPass#001"},
    )
    assert login_res.status_code == 200
    body = login_res.json()
    assert body["user"]["username"] == "stu001"
    assert body["user"]["role"] == "student"
    assert body["user"]["student_id"] == "STU_001"
    assert "password_hash" not in body["user"]
    csrf_token = body["csrf_token"]
    raw_cookie = login_res.cookies.get(SESSION_COOKIE_NAME)
    assert raw_cookie

    # Raw token is NOT stored in DB (only SHA-256 hash)
    with db_session(db_file) as conn:
        hashed = hash_session_token(raw_cookie)
        s_row = conn.execute(
            "SELECT session_id, revoked_at FROM user_sessions WHERE session_id = ?;",
            (hashed,),
        ).fetchone()
        assert s_row is not None
        assert s_row["revoked_at"] is None
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM user_sessions WHERE session_id = ?;",
            (raw_cookie,),
        ).fetchone()["c"] == 0

    # /me works with active session cookie
    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["user"]["username"] == "stu001"

    # Logout without CSRF token is rejected (403)
    assert client.post("/api/v1/auth/logout").status_code == 403

    # Logout with valid CSRF token invalidates session
    logout_res = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert logout_res.status_code == 200
    assert logout_res.json()["status"] == "logged_out"

    # Reusing old token after logout fails with 401
    stale_client = TestClient(app)
    stale_client.cookies.set(SESSION_COOKIE_NAME, raw_cookie)
    assert stale_client.get("/api/v1/auth/me").status_code == 401


def test_expired_session_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = _setup_auth_db(tmp_path, monkeypatch)
    client = TestClient(app)

    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "stu001", "password": "StudentPass#001"},
    )
    assert login_res.status_code == 200
    raw_cookie = login_res.cookies.get(SESSION_COOKIE_NAME)
    assert raw_cookie

    # Force expiration in DB
    past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    with db_session(db_file) as conn:
        conn.execute(
            "UPDATE user_sessions SET expires_at = ? WHERE session_id = ?;",
            (past, hash_session_token(raw_cookie)),
        )

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/students/STU_001/progress").status_code == 401


def test_student_rbac_and_csrf_enforcement(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_auth_db(tmp_path, monkeypatch)
    client = TestClient(app)

    # Unauthenticated access to protected student routes -> 401
    assert client.get("/api/v1/students").status_code == 401
    assert client.get("/api/v1/students/STU_001/mastery").status_code == 401
    assert client.get("/api/v1/students/STU_001/progress").status_code == 401
    assert client.get("/api/v1/students/STU_001/engagement-events").status_code == 401
    assert client.get("/api/v1/students/STU_001/goals").status_code == 401
    assert client.get("/api/v1/students/STU_001/recommendation-history").status_code == 401
    assert client.post("/api/v1/recommend", json={"student_id": "STU_001", "top_k": 3}).status_code == 401

    # Public routes remain accessible
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/content").status_code == 200
    assert (
        client.post(
            "/api/v1/verify",
            json={"response_text": "A stack operates on a Last-In-First-Out (LIFO) order."},
        ).status_code
        == 200
    )

    # Login as STU_001
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "stu001", "password": "StudentPass#001"},
    )
    csrf = login_res.json()["csrf_token"]

    # Student can access own mastery, progress, engagement, and recommend
    assert client.get("/api/v1/students/STU_001/mastery").status_code == 200
    assert client.get("/api/v1/students/STU_001/progress").status_code == 200
    assert client.get("/api/v1/students/STU_001/engagement-events").status_code == 200
    assert (
        client.post(
            "/api/v1/recommend",
            json={"student_id": "STU_001", "top_k": 3},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 200
    )

    # State-changing request without CSRF -> 403
    assert (
        client.put(
            "/api/v1/students/STU_001/progress/CNT_001",
            json={"status": "in_progress", "progress_percent": 20.0},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/students/STU_002/goals").status_code == 403
    assert client.get("/api/v1/students/STU_002/recommendation-history").status_code == 403
    assert (
        client.put(
            "/api/v1/students/STU_002/goals",
            json={"topic_id": "TOPIC_001", "target_score": 85.0},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 403
    )

    # State-changing request with CSRF -> 200 / 201
    assert (
        client.put(
            "/api/v1/students/STU_001/progress/CNT_001",
            json={"status": "in_progress", "progress_percent": 20.0},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/students/STU_001/engagement-events",
            json={"event_type": "content_started", "content_id": "CNT_001"},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 201
    )

    # Student attempting to access another student's data -> 403 Forbidden
    assert client.get("/api/v1/students/STU_002/mastery").status_code == 403
    assert client.get("/api/v1/students/STU_002/progress").status_code == 403
    assert client.get("/api/v1/students/STU_002/engagement-events").status_code == 403
    assert (
        client.put(
            "/api/v1/students/STU_002/progress/CNT_001",
            json={"status": "in_progress", "progress_percent": 10.0},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/recommend",
            json={"student_id": "STU_002", "top_k": 3},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 403
    )

    # Student attempting to list all students -> 403 Forbidden
    assert client.get("/api/v1/students").status_code == 403


def test_admin_rbac_access(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _setup_auth_db(tmp_path, monkeypatch)
    client = TestClient(app)

    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin01", "password": "AdminStrongPass#99"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == "admin"

    # Admin can list all students and view any student's mastery/progress/events
    list_res = client.get("/api/v1/students")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 35
    assert client.get("/api/v1/students/STU_001/mastery").status_code == 200
    assert client.get("/api/v1/students/STU_002/progress").status_code == 200
    assert client.get("/api/v1/students/STU_002/engagement-events").status_code == 200
    assert client.get("/api/v1/students/STU_002/goals").status_code == 200
    assert client.get("/api/v1/students/STU_002/recommendation-history").status_code == 200

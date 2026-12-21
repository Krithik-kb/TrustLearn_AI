"""Focused tests for configurable TRUSTLEARN_COOKIE_SAMESITE cookie behavior."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.auth.security import COOKIE_SAMESITE_ENV_VAR, get_cookie_samesite
from backend.db.seed import ensure_database_seeded
from backend.main import app


def test_default_samesite_is_lax(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(COOKIE_SAMESITE_ENV_VAR, raising=False)
    monkeypatch.delenv("TRUSTLEARN_COOKIE_SECURE", raising=False)
    assert get_cookie_samesite() == "lax"


def test_samesite_strict_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(COOKIE_SAMESITE_ENV_VAR, "Strict")
    monkeypatch.delenv("TRUSTLEARN_COOKIE_SECURE", raising=False)
    assert get_cookie_samesite() == "strict"


def test_samesite_none_allowed_when_secure_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(COOKIE_SAMESITE_ENV_VAR, "none")
    monkeypatch.setenv("TRUSTLEARN_COOKIE_SECURE", "true")
    assert get_cookie_samesite() == "none"


def test_samesite_none_rejected_when_secure_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(COOKIE_SAMESITE_ENV_VAR, "none")
    monkeypatch.setenv("TRUSTLEARN_COOKIE_SECURE", "false")
    with pytest.raises(ValueError, match="TRUSTLEARN_COOKIE_SECURE=true"):
        get_cookie_samesite()


@pytest.mark.parametrize("bad_value", ["invalid", "cross-site", "true", "lax; secure"])
def test_invalid_samesite_value_rejected(
    monkeypatch: pytest.MonkeyPatch,
    bad_value: str,
) -> None:
    monkeypatch.setenv(COOKIE_SAMESITE_ENV_VAR, bad_value)
    monkeypatch.setenv("TRUSTLEARN_COOKIE_SECURE", "true")
    with pytest.raises(ValueError, match="Invalid TRUSTLEARN_COOKIE_SAMESITE"):
        get_cookie_samesite()


def test_login_and_logout_cookies_use_configured_samesite(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "samesite_cookie.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    monkeypatch.setenv("TRUSTLEARN_COOKIE_SECURE", "true")
    monkeypatch.setenv(COOKIE_SAMESITE_ENV_VAR, "none")

    ensure_database_seeded(db_path=db_file)
    create_user_account(
        username="stu_cookie",
        email="stu_cookie@example.edu",
        password="StrongPassword!123",
        role="student",
        student_id="STU_001",
        db_path=db_file,
    )

    with TestClient(app, base_url="https://testserver") as client:
        login_res = client.post(
            "/api/v1/auth/login",
            json={"username": "stu_cookie", "password": "StrongPassword!123"},
        )
        assert login_res.status_code == 200
        set_cookie = login_res.headers.get("set-cookie", "").lower()
        assert "trustlearn_session=" in set_cookie
        assert "httponly" in set_cookie
        assert "secure" in set_cookie
        assert "samesite=none" in set_cookie
        assert "path=/" in set_cookie

        csrf = login_res.json()["csrf_token"]
        logout_res = client.post(
            "/api/v1/auth/logout",
            headers={"X-CSRF-Token": csrf},
        )
        assert logout_res.status_code == 200
        del_cookie = logout_res.headers.get("set-cookie", "").lower()
        assert "trustlearn_session=" in del_cookie
        assert "samesite=none" in del_cookie
        assert "secure" in del_cookie
        assert "path=/" in del_cookie


def test_login_and_logout_cookies_default_to_lax(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "samesite_default.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    monkeypatch.delenv(COOKIE_SAMESITE_ENV_VAR, raising=False)
    monkeypatch.setenv("TRUSTLEARN_COOKIE_SECURE", "false")

    ensure_database_seeded(db_path=db_file)
    create_user_account(
        username="stu_lax",
        email="stu_lax@example.edu",
        password="StrongPassword!123",
        role="student",
        student_id="STU_002",
        db_path=db_file,
    )

    with TestClient(app) as client:
        login_res = client.post(
            "/api/v1/auth/login",
            json={"username": "stu_lax", "password": "StrongPassword!123"},
        )
        assert login_res.status_code == 200
        set_cookie = login_res.headers.get("set-cookie", "").lower()
        assert "trustlearn_session=" in set_cookie
        assert "httponly" in set_cookie
        assert "samesite=lax" in set_cookie
        assert "path=/" in set_cookie

        csrf = login_res.json()["csrf_token"]
        logout_res = client.post(
            "/api/v1/auth/logout",
            headers={"X-CSRF-Token": csrf},
        )
        assert logout_res.status_code == 200
        del_cookie = logout_res.headers.get("set-cookie", "").lower()
        assert "trustlearn_session=" in del_cookie
        assert "samesite=lax" in del_cookie
        assert "path=/" in del_cookie

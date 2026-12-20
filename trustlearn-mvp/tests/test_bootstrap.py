"""Focused tests for secure idempotent presentation-account startup bootstrap."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from backend.auth.repository import authenticate_user, create_user_account
from backend.bootstrap import (
    BOOTSTRAP_ENABLE_ENV_VAR,
    BOOTSTRAP_PASSWORD_ENV_VAR,
    PRESENTATION_EMAIL,
    PRESENTATION_ROLE,
    PRESENTATION_STUDENT_ID,
    PRESENTATION_USERNAME,
    bootstrap_presentation_account,
    is_bootstrap_enabled,
    main,
)
from backend.db.seed import ensure_database_seeded


def test_bootstrap_disabled_by_default_starts_uvicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(BOOTSTRAP_ENABLE_ENV_VAR, raising=False)
    monkeypatch.delenv(BOOTSTRAP_PASSWORD_ENV_VAR, raising=False)
    monkeypatch.setenv("HOST", "127.0.0.1")
    monkeypatch.setenv("PORT", "9123")

    assert is_bootstrap_enabled() is False

    mock_run = MagicMock()
    with patch("uvicorn.run", mock_run):
        assert main() == 0

    mock_run.assert_called_once_with(
        "backend.main:app", host="127.0.0.1", port=9123, workers=1
    )


def test_first_time_creation_and_password_never_logged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_file = tmp_path / "bootstrap_first.db"
    secret = "Str0ng!Demo#Pass99"
    monkeypatch.setenv(BOOTSTRAP_ENABLE_ENV_VAR, "true")
    monkeypatch.setenv(BOOTSTRAP_PASSWORD_ENV_VAR, secret)

    result = bootstrap_presentation_account(db_path=db_file)
    assert result == "created"

    captured = capsys.readouterr()
    assert secret not in captured.out
    assert secret not in captured.err
    assert "pbkdf2_sha256" not in captured.out
    assert "pbkdf2_sha256" not in captured.err

    user = authenticate_user(PRESENTATION_USERNAME, secret, db_path=db_file)
    assert user is not None
    assert user["username"] == PRESENTATION_USERNAME
    assert user["email"] == PRESENTATION_EMAIL
    assert user["student_id"] == PRESENTATION_STUDENT_ID
    assert user["role"] == PRESENTATION_ROLE


def test_repeated_startup_is_idempotent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_file = tmp_path / "bootstrap_repeat.db"
    secret = "Str0ng!Demo#Pass99"
    monkeypatch.setenv(BOOTSTRAP_PASSWORD_ENV_VAR, secret)

    assert bootstrap_presentation_account(db_path=db_file) == "created"
    assert bootstrap_presentation_account(db_path=db_file) == "existing_verified"

    captured = capsys.readouterr()
    assert secret not in captured.out
    assert secret not in captured.err
    assert "already exists and matches expected details" in captured.out


def test_mismatched_existing_account_fails_startup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "bootstrap_mismatch.db"
    ensure_database_seeded(db_path=db_file)
    create_user_account(
        username=PRESENTATION_USERNAME,
        email="other_user@gmail.com",
        password="OtherPassword!123",
        role="student",
        student_id=PRESENTATION_STUDENT_ID,
        db_path=db_file,
    )

    monkeypatch.setenv(BOOTSTRAP_PASSWORD_ENV_VAR, "Str0ng!Demo#Pass99")
    with pytest.raises(RuntimeError, match="email mismatch"):
        bootstrap_presentation_account(db_path=db_file)


def test_missing_password_fails_startup_without_starting_uvicorn(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(tmp_path / "bootstrap_nopw.db"))
    monkeypatch.setenv(BOOTSTRAP_ENABLE_ENV_VAR, "true")
    monkeypatch.delenv(BOOTSTRAP_PASSWORD_ENV_VAR, raising=False)

    mock_run = MagicMock()
    with patch("uvicorn.run", mock_run):
        assert main() == 1

    mock_run.assert_not_called()
    captured = capsys.readouterr()
    assert BOOTSTRAP_PASSWORD_ENV_VAR in captured.err


def test_database_failure_aborts_startup_without_starting_uvicorn(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(BOOTSTRAP_ENABLE_ENV_VAR, "true")
    monkeypatch.setenv(BOOTSTRAP_PASSWORD_ENV_VAR, "Str0ng!Demo#Pass99")

    mock_run = MagicMock()
    with (
        patch("backend.bootstrap.ensure_database_seeded", side_effect=OSError("disk full")),
        patch("uvicorn.run", mock_run),
    ):
        assert main() == 1

    mock_run.assert_not_called()
    captured = capsys.readouterr()
    assert "disk full" in captured.err
    assert "Str0ng!Demo#Pass99" not in captured.err

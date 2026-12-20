"""Tests for persistent, timezone-aware student learning streak tracking."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.config import DB_PATH_ENV_VAR
from backend.db.connection import db_session
from backend.db.repositories import get_student_learning_streak
from backend.db.seed import seed_database
from backend.main import app


def _insert_event(
    db_file: Path,
    student_id: str,
    event_type: str,
    created_at_iso: str,
    content_id: str = "CNT_001",
    topic_id: str = "TOPIC_001",
) -> None:
    with db_session(db_file) as conn:
        conn.execute(
            """
            INSERT INTO engagement_events (
                student_id, content_id, topic_id, event_type, duration_seconds, metadata_json, created_at
            )
            VALUES (?, ?, ?, ?, 60, '{}', ?);
            """,
            (student_id, content_id, topic_id, event_type, created_at_iso),
        )


def test_streak_first_time_user_and_same_day_deduplication(tmp_path: Path) -> None:
    db_file = tmp_path / "streak_dedup.db"
    seed_database(db_path=db_file, strict=True)
    ref_now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)

    # First-time user with no activity
    empty = get_student_learning_streak("STU_001", timezone_name="UTC", now_utc=ref_now, db_path=db_file)
    assert empty["current_streak"] == 0
    assert empty["longest_streak"] == 0
    assert empty["completed_today"] is False
    assert empty["active_days_last_7"] == 0
    assert len(empty["last_7_days"]) == 7

    # Multiple qualifying activities on the same UTC day count as 1 day
    _insert_event(db_file, "STU_001", "content_started", "2026-12-19T08:00:00+00:00")
    _insert_event(db_file, "STU_001", "content_completed", "2026-12-19T09:30:00+00:00")
    _insert_event(db_file, "STU_001", "quiz_attempted", "2026-12-19T11:00:00+00:00")
    # Non-qualifying passive view does not inflate
    _insert_event(db_file, "STU_001", "content_viewed", "2026-12-18T10:00:00+00:00")

    same_day = get_student_learning_streak("STU_001", timezone_name="UTC", now_utc=ref_now, db_path=db_file)
    assert same_day["current_streak"] == 1
    assert same_day["longest_streak"] == 1
    assert same_day["completed_today"] is True
    assert same_day["active_days_last_7"] == 1


def test_streak_consecutive_missed_days_and_longest_streak(tmp_path: Path) -> None:
    db_file = tmp_path / "streak_gaps.db"
    seed_database(db_path=db_file, strict=True)
    ref_now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)

    # Older 4-day streak (Dec 10-13), missed Dec 14-16, active Dec 17-18 (not yet today Dec 19)
    for day in ("10", "11", "12", "13", "17", "18"):
        _insert_event(db_file, "STU_001", "content_completed", f"2026-12-{day}T15:00:00+00:00")

    res_yesterday = get_student_learning_streak("STU_001", timezone_name="UTC", now_utc=ref_now, db_path=db_file)
    assert res_yesterday["completed_today"] is False
    assert res_yesterday["current_streak"] == 2  # Dec 17 & 18 still alive
    assert res_yesterday["longest_streak"] == 4

    # If reference time advances to Dec 20 (Dec 19 was missed), current streak resets to 0
    ref_missed = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    res_broken = get_student_learning_streak("STU_001", timezone_name="UTC", now_utc=ref_missed, db_path=db_file)
    assert res_broken["current_streak"] == 0
    assert res_broken["longest_streak"] == 4


def test_streak_timezone_boundary_handling(tmp_path: Path) -> None:
    db_file = tmp_path / "streak_tz.db"
    seed_database(db_path=db_file, strict=True)

    # Event at 2026-12-18T20:00:00Z is Dec 18 in UTC, but Dec 19 01:30 in UTC+05:30 (Asia/Kolkata)
    _insert_event(db_file, "STU_001", "quiz_attempted", "2026-12-18T20:00:00+00:00")
    ref_now = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)  # Dec 19 in both UTC and +05:30

    in_utc = get_student_learning_streak("STU_001", timezone_name="UTC", now_utc=ref_now, db_path=db_file)
    assert in_utc["completed_today"] is False  # Dec 18 in UTC

    in_ist = get_student_learning_streak(
        "STU_001",
        timezone_name="Asia/Kolkata",
        tz_offset_minutes=330,
        now_utc=ref_now,
        db_path=db_file,
    )
    assert in_ist["completed_today"] is True  # Dec 19 in IST (+05:30)
    assert in_ist["current_streak"] == 1


def test_streak_api_auth_isolation_and_live_updates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "streak_api.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="streak_stu001",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        email="streak_stu001@example.edu",
        db_path=db_file,
    )

    client = TestClient(app)
    assert client.get("/api/v1/students/STU_001/streak").status_code == 401

    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "streak_stu001", "password": "StudentPass#001"},
    )
    assert login_res.status_code == 200
    csrf = login_res.json()["csrf_token"]

    # Student isolation: STU_001 cannot read STU_002 streak
    assert client.get("/api/v1/students/STU_002/streak").status_code == 403

    # Initial streak is 0
    r0 = client.get("/api/v1/students/STU_001/streak?timezone=UTC&tz_offset_minutes=0")
    assert r0.status_code == 200
    assert r0.json()["current_streak"] == 0
    assert r0.json()["completed_today"] is False

    # Completing a lesson updates persisted streak immediately
    put_res = client.put(
        "/api/v1/students/STU_001/progress/CNT_001",
        headers={"X-CSRF-Token": csrf},
        json={"status": "completed", "progress_percent": 100, "time_spent_minutes": 10},
    )
    assert put_res.status_code == 200

    r1 = client.get("/api/v1/students/STU_001/streak?timezone=UTC&tz_offset_minutes=0")
    assert r1.status_code == 200
    body = r1.json()
    assert body["current_streak"] == 1
    assert body["longest_streak"] == 1
    assert body["completed_today"] is True
    assert body["active_days_last_7"] == 1

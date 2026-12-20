"""Focused tests for learning progress and engagement tracking APIs."""

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.config import SCHEMA_VERSION
from backend.db.connection import db_session
from backend.db.schema import get_schema_version, init_db
from backend.db.seed import seed_database
from backend.main import app


def _login_admin(db_file: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="progress_admin",
        email="progress_admin@example.edu",
        password="AdminTestPass#123",
        role="admin",
        db_path=db_file,
    )
    client = TestClient(app)
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "progress_admin", "password": "AdminTestPass#123"},
    )
    assert res.status_code == 200
    client.headers["X-CSRF-Token"] = res.json()["csrf_token"]
    return client


def test_learning_progress_crud_partial_update_and_duplicate_prevention(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "progress_crud.db"
    client = _login_admin(db_file, monkeypatch)

    # 1. Empty progress initially
    res_empty = client.get("/api/v1/students/STU_001/progress")
    assert res_empty.status_code == 200
    assert res_empty.json()["total"] == 0
    assert res_empty.json()["items"] == []

    # 2. Create progress via PUT
    res_create = client.put(
        "/api/v1/students/STU_001/progress/CNT_001",
        json={"status": "in_progress", "progress_percent": 40.0, "time_spent_minutes": 12},
    )
    assert res_create.status_code == 200
    created = res_create.json()
    assert created["student_id"] == "STU_001"
    assert created["content_id"] == "CNT_001"
    assert created["status"] == "in_progress"
    assert created["progress_percent"] == 40.0
    assert created["time_spent_minutes"] == 12
    assert created["completed_at"] is None
    assert created["updated_at"].endswith("+00:00")

    # 3. Update existing progress via PUT (must not duplicate)
    res_update = client.put(
        "/api/v1/students/STU_001/progress/CNT_001",
        json={"status": "in_progress", "progress_percent": 65.0, "time_spent_minutes": 20},
    )
    assert res_update.status_code == 200
    assert res_update.json()["progress_id"] == created["progress_id"]
    assert res_update.json()["progress_percent"] == 65.0

    # Verify DB-level UNIQUE(student_id, content_id) constraint also prevents duplicates
    with db_session(db_file) as conn:
        cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM learning_progress WHERE student_id='STU_001' AND content_id='CNT_001';"
        ).fetchone()["c"]
        assert cnt == 1
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO learning_progress (student_id, content_id, topic_id, status, progress_percent)
                VALUES ('STU_001', 'CNT_001', 'TOPIC_001', 'not_started', 0.0);
                """
            )

    # 4. Partial update via PATCH preserves unspecified fields and sets completed_at on completion
    res_patch_pct = client.patch(
        "/api/v1/students/STU_001/progress/CNT_001",
        json={"progress_percent": 80.0},
    )
    assert res_patch_pct.status_code == 200
    patched = res_patch_pct.json()
    assert patched["status"] == "in_progress"
    assert patched["progress_percent"] == 80.0
    assert patched["time_spent_minutes"] == 20
    assert patched["completed_at"] is None

    res_patch_done = client.patch(
        "/api/v1/students/STU_001/progress/CNT_001",
        json={"status": "completed", "progress_percent": 100.0},
    )
    assert res_patch_done.status_code == 200
    done = res_patch_done.json()
    assert done["status"] == "completed"
    assert done["progress_percent"] == 100.0
    assert done["time_spent_minutes"] == 20
    assert done["completed_at"] is not None
    assert done["completed_at"].endswith("+00:00")


def test_progress_validation_errors_and_unknown_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "progress_validation.db"
    client = _login_admin(db_file, monkeypatch)

    # Invalid status and percentage
    assert (
        client.put(
            "/api/v1/students/STU_001/progress/CNT_001",
            json={"status": "invalid_state", "progress_percent": 50.0},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/students/STU_001/progress/CNT_001",
            json={"status": "in_progress", "progress_percent": 120.0},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/students/STU_001/progress/CNT_001",
            json={"status": "in_progress", "progress_percent": -5.0},
        ).status_code
        == 422
    )
    assert client.patch("/api/v1/students/STU_001/progress/CNT_001", json={}).status_code == 422

    # Unknown student / content / missing progress for PATCH
    assert client.get("/api/v1/students/STU_UNKNOWN/progress").status_code == 404
    assert (
        client.put(
            "/api/v1/students/STU_UNKNOWN/progress/CNT_001",
            json={"status": "in_progress", "progress_percent": 10.0},
        ).status_code
        == 404
    )
    assert (
        client.put(
            "/api/v1/students/STU_001/progress/CNT_UNKNOWN",
            json={"status": "in_progress", "progress_percent": 10.0},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            "/api/v1/students/STU_001/progress/CNT_002",
            json={"progress_percent": 10.0},
        ).status_code
        == 404
    )


def test_progress_filtering_and_pagination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "progress_filter.db"
    client = _login_admin(db_file, monkeypatch)

    client.put(
        "/api/v1/students/STU_001/progress/CNT_001",
        json={"status": "completed", "progress_percent": 100.0, "time_spent_minutes": 15},
    )
    client.put(
        "/api/v1/students/STU_001/progress/CNT_002",
        json={"status": "in_progress", "progress_percent": 50.0, "time_spent_minutes": 8},
    )
    client.put(
        "/api/v1/students/STU_001/progress/CNT_003",
        json={"status": "not_started", "progress_percent": 0.0, "time_spent_minutes": 0},
    )

    res_all = client.get("/api/v1/students/STU_001/progress?limit=2&offset=1")
    assert res_all.status_code == 200
    assert res_all.json()["total"] == 3
    assert len(res_all.json()["items"]) == 2

    res_filtered = client.get("/api/v1/students/STU_001/progress?status=completed")
    assert res_filtered.status_code == 200
    assert res_filtered.json()["total"] == 1
    assert res_filtered.json()["items"][0]["content_id"] == "CNT_001"


def test_engagement_events_append_filter_pagination_and_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "engagement_events.db"
    client = _login_admin(db_file, monkeypatch)

    # Record multiple append-only events
    e1 = client.post(
        "/api/v1/students/STU_001/engagement-events",
        json={
            "event_type": "content_viewed",
            "content_id": "CNT_001",
            "duration_seconds": 45,
            "metadata": {"source": "recommendations", "rank": 1},
        },
    )
    assert e1.status_code == 201
    b1 = e1.json()
    assert b1["student_id"] == "STU_001"
    assert b1["content_id"] == "CNT_001"
    assert b1["topic_id"] == "TOPIC_001"
    assert b1["metadata"] == {"rank": 1, "source": "recommendations"}
    assert b1["created_at"].endswith("+00:00")

    e2 = client.post(
        "/api/v1/students/STU_001/engagement-events",
        json={"event_type": "content_started", "content_id": "CNT_001", "duration_seconds": 120},
    )
    assert e2.status_code == 201
    assert e2.json()["event_id"] > b1["event_id"]

    e3 = client.post(
        "/api/v1/students/STU_001/engagement-events",
        json={"event_type": "bookmark_added", "content_id": "CNT_002"},
    )
    assert e3.status_code == 201

    # Invalid event type / unknown student / unknown content
    assert (
        client.post(
            "/api/v1/students/STU_001/engagement-events",
            json={"event_type": "arbitrary_unknown_event"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/students/STU_UNKNOWN/engagement-events",
            json={"event_type": "content_viewed", "content_id": "CNT_001"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/students/STU_001/engagement-events",
            json={"event_type": "content_viewed", "content_id": "CNT_UNKNOWN"},
        ).status_code
        == 404
    )
    assert client.get("/api/v1/students/STU_UNKNOWN/engagement-events").status_code == 404

    # Filtering & pagination
    res_page = client.get("/api/v1/students/STU_001/engagement-events?limit=2&offset=1")
    assert res_page.status_code == 200
    assert res_page.json()["total"] == 3
    assert len(res_page.json()["events"]) == 2

    res_filter = client.get("/api/v1/students/STU_001/engagement-events?event_type=bookmark_added")
    assert res_filter.status_code == 200
    assert res_filter.json()["total"] == 1
    assert res_filter.json()["events"][0]["content_id"] == "CNT_002"


def test_progress_and_engagement_transaction_rollback_and_schema_version(tmp_path: Path) -> None:
    db_file = tmp_path / "rollback_v2.db"
    assert init_db(db_file) == SCHEMA_VERSION
    assert get_schema_version(db_file) == SCHEMA_VERSION
    seed_database(db_path=db_file, strict=True)

    with pytest.raises(RuntimeError):
        with db_session(db_file) as conn:
            conn.execute(
                """
                INSERT INTO learning_progress (student_id, content_id, topic_id, status, progress_percent)
                VALUES ('STU_001', 'CNT_001', 'TOPIC_001', 'in_progress', 25.0);
                """
            )
            conn.execute(
                """
                INSERT INTO engagement_events (student_id, content_id, topic_id, event_type, duration_seconds)
                VALUES ('STU_001', 'CNT_001', 'TOPIC_001', 'content_viewed', 30);
                """
            )
            raise RuntimeError("Simulated transaction failure")

    with db_session(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM learning_progress;").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM engagement_events;").fetchone()["c"] == 0


def test_existing_student_and_content_api_compatibility(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "compat.db"
    client = _login_admin(db_file, monkeypatch)

    assert client.get("/api/v1/students").json()["total"] == 35
    assert client.get("/api/v1/students/STU_001/mastery").status_code == 200
    assert client.get("/api/v1/content").json()["total"] == 50

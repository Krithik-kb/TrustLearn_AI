"""Tests for SQLite persistence foundation, idempotent seeding, and v1 listing APIs."""

import shutil
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
import backend.db.schema as schema_module

from backend.auth.repository import create_user_account
from backend.db.config import DATASETS_DIR, SCHEMA_VERSION
from backend.db.connection import db_session
from backend.db.schema import get_schema_version, init_db
from backend.db.seed import seed_database
from backend.main import app


def test_v9_to_v10_migration_preserves_existing_data(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "migration_v10.db"
    original_migrations = dict(schema_module.MIGRATIONS)
    monkeypatch.setattr(
        schema_module,
        "MIGRATIONS",
        {version: data for version, data in original_migrations.items() if version <= 9},
    )
    assert init_db(db_file) == 9
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="migration_student",
        email="migration_student@example.edu",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        db_path=db_file,
    )

    from backend.db.repositories import upsert_student_progress
    upsert_student_progress(
        "STU_001",
        "CNT_001",
        "in_progress",
        35.0,
        time_spent_minutes=12,
        db_path=db_file,
    )

    monkeypatch.setattr(schema_module, "MIGRATIONS", original_migrations)
    assert init_db(db_file) == 10

    with db_session(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM students WHERE student_id='STU_001';").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM learning_progress WHERE student_id='STU_001';").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM users WHERE username='migration_student';").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM student_goals;").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM recommendation_history;").fetchone()[0] == 0


def test_schema_initialization_and_foreign_keys(tmp_path: Path) -> None:
    db_file = tmp_path / "test_schema.db"
    version = init_db(db_file)
    assert version == SCHEMA_VERSION
    assert get_schema_version(db_file) == SCHEMA_VERSION

    # Repeatable initialization does not fail or duplicate migrations
    assert init_db(db_file) == SCHEMA_VERSION

    with db_session(db_file) as conn:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        expected_tables = {
            "schema_migrations",
            "students",
            "topics",
            "learning_content",
            "student_topic_performance",
            "learning_progress",
            "engagement_events",
        }
        assert expected_tables.issubset(tables)

        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_enabled == 1

        # Foreign key constraint prevents orphaned learning_content
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO learning_content (
                    content_id, title, topic_id, content_type, difficulty,
                    estimated_minutes, description, learning_objective,
                    source_type, source_name, source_url, synthetic
                )
                VALUES ('CNT_BAD', 'Bad', 'TOPIC_MISSING', 'article', 'easy',
                        10, 'desc', 'obj', 'docs', 'src', 'https://example.com', 0);
                """
            )


def test_transaction_rollback_on_exception(tmp_path: Path) -> None:
    db_file = tmp_path / "test_rollback.db"
    init_db(db_file)

    with pytest.raises(RuntimeError):
        with db_session(db_file) as conn:
            conn.execute(
                """
                INSERT INTO topics (topic_id, topic_name, subject, description, difficulty, prerequisite_topic_ids)
                VALUES ('TOPIC_TMP', 'Temp Topic', 'CS', 'desc', 'easy', '');
                """
            )
            raise RuntimeError("Force rollback")

    with db_session(db_file) as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM topics WHERE topic_id = 'TOPIC_TMP';").fetchone()
        assert row["cnt"] == 0


def test_idempotent_seeding_from_production_csvs(tmp_path: Path) -> None:
    db_file = tmp_path / "test_seed.db"

    first = seed_database(db_path=db_file, strict=True)
    assert not first.has_errors
    assert first.topics_inserted == 12
    assert first.students_inserted == 35
    assert first.content_inserted == 50
    assert first.performance_inserted == 210

    second = seed_database(db_path=db_file, strict=True)
    assert not second.has_errors
    assert second.topics_inserted == 0
    assert second.topics_updated == 12
    assert second.students_inserted == 0
    assert second.students_updated == 35
    assert second.content_inserted == 0
    assert second.content_updated == 50
    assert second.performance_inserted == 0
    assert second.performance_updated == 210

    with db_session(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM topics;").fetchone()["c"] == 12
        assert conn.execute("SELECT COUNT(*) AS c FROM students;").fetchone()["c"] == 35
        assert conn.execute("SELECT COUNT(*) AS c FROM learning_content;").fetchone()["c"] == 50
        assert conn.execute("SELECT COUNT(*) AS c FROM student_topic_performance;").fetchone()["c"] == 210


def test_seeding_reports_invalid_relationships(tmp_path: Path) -> None:
    csv_dir = tmp_path / "datasets"
    csv_dir.mkdir()
    for name in ("topics.csv", "students.csv", "learning_content.csv", "student_topic_performance.csv"):
        shutil.copy2(DATASETS_DIR / name, csv_dir / name)

    with (csv_dir / "learning_content.csv").open("a", encoding="utf-8") as f:
        f.write(
            "\nCNT_999,Broken Content,TOPIC_999,article,beginner,10,Desc,Obj,docs,Src,https://example.com,false"
        )
    with (csv_dir / "student_topic_performance.csv").open("a", encoding="utf-8") as f:
        f.write("\nSTU_999,TOPIC_001,50.0,weakness,10,5")

    db_file = tmp_path / "test_invalid.db"
    report = seed_database(db_path=db_file, datasets_dir=csv_dir, strict=False)
    assert report.has_errors
    assert any("CNT_999" in msg and "TOPIC_999" in msg for msg in report.invalid_relationships)
    assert any("STU_999" in msg for msg in report.invalid_relationships)

    with pytest.raises(ValueError, match="Invalid dataset relationships"):
        seed_database(db_path=db_file, datasets_dir=csv_dir, strict=True)


def test_v1_students_and_content_listing_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "api_test.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="sqlite_admin",
        email="sqlite_admin@example.edu",
        password="AdminTestPass#123",
        role="admin",
        db_path=db_file,
    )

    client = TestClient(app)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "sqlite_admin", "password": "AdminTestPass#123"},
    )
    assert login_res.status_code == 200
    # List all students
    res = client.get("/api/v1/students")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 35
    assert len(body["students"]) == 35
    assert body["students"][0]["student_id"] == "STU_001"

    # Pagination & filtering on students
    res_page = client.get("/api/v1/students?limit=5&offset=5")
    assert res_page.status_code == 200
    assert res_page.json()["total"] == 35
    assert len(res_page.json()["students"]) == 5
    assert res_page.json()["students"][0]["student_id"] == "STU_006"

    res_filter = client.get("/api/v1/students?search=STU_001")
    assert res_filter.status_code == 200
    assert res_filter.json()["total"] == 1
    assert res_filter.json()["students"][0]["student_id"] == "STU_001"

    # Existing mastery endpoint preserved without route conflict
    res_mastery = client.get("/api/v1/students/STU_001/mastery")
    assert res_mastery.status_code == 200
    assert res_mastery.json()["student_id"] == "STU_001"

    # List all learning content
    res_content = client.get("/api/v1/content")
    assert res_content.status_code == 200
    c_body = res_content.json()
    assert c_body["total"] == 50
    assert len(c_body["items"]) == 50
    assert c_body["items"][0]["content_id"] == "CNT_001"
    assert c_body["items"][0]["topic_name"]

    # Pagination & filtering on content
    res_c_page = client.get("/api/v1/content?limit=10&offset=10")
    assert res_c_page.status_code == 200
    assert res_c_page.json()["total"] == 50
    assert len(res_c_page.json()["items"]) == 10

    res_c_filter = client.get("/api/v1/content?topic_id=TOPIC_001")
    assert res_c_filter.status_code == 200
    assert res_c_filter.json()["total"] > 0
    assert all(item["topic_id"] == "TOPIC_001" for item in res_c_filter.json()["items"])

    # Single content detail + 404
    res_c_detail = client.get("/api/v1/content/CNT_001")
    assert res_c_detail.status_code == 200
    assert res_c_detail.json()["content_id"] == "CNT_001"

    res_c_missing = client.get("/api/v1/content/CNT_DOES_NOT_EXIST")
    assert res_c_missing.status_code == 404

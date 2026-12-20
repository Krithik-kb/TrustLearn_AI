"""Regression tests for POST /api/v1/recommend <-> POST /rank scoring alignment and docker-compose persistence config."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.seed import seed_database
from backend.main import app


def _setup_student_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "gap_closure.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="gap_stu001",
        email="gap_stu001@example.edu",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        db_path=db_file,
    )
    client = TestClient(app)
    res = client.post("/api/v1/auth/login", json={"username": "gap_stu001", "password": "StudentPass#001"})
    assert res.status_code == 200
    client.headers["X-CSRF-Token"] = res.json()["csrf_token"]
    return client


def test_recommend_v1_and_rank_apply_consistent_ps2_safety_and_scoring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _setup_student_client(tmp_path, monkeypatch)

    candidates = [
        {
            "content_id": "CNT_002",
            "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."],
        },
        {
            "content_id": "CNT_009",
            "claims": ["A stack operates on a First-In-First-Out (FIFO) order."],
        },
    ]

    rec_res = client.post(
        "/api/v1/recommend",
        json={"student_id": "STU_001", "top_k": 2, "candidates": candidates},
    )
    rank_res = client.post(
        "/rank",
        json={"student_id": "STU_001", "top_k": 2, "candidates": candidates},
    )
    assert rec_res.status_code == 200
    assert rank_res.status_code == 200

    rec_items = rec_res.json()["recommendations"]
    rank_items = rank_res.json()["ranked_resources"]

    assert [i["content_id"] for i in rec_items] == [i["content_id"] for i in rank_items]
    assert rec_items[0]["content_id"] == "CNT_002"
    assert rec_items[1]["content_id"] == "CNT_009"
    assert rec_items[0]["score"] == rank_items[0]["ranking_score"]
    assert rec_items[1]["score"] == rank_items[1]["ranking_score"]
    assert "CONTRADICTION_WARNING" in rec_items[1]["reason"]


def test_recommend_v1_default_catalog_uses_ranking_safety_scoring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _setup_student_client(tmp_path, monkeypatch)

    res = client.post(
        "/api/v1/recommend",
        json={"student_id": "STU_001", "top_k": 5, "context": {"current_topic": "TOPIC_001"}},
    )
    assert res.status_code == 200
    items = res.json()["recommendations"]
    assert len(items) == 5
    scores = [i["score"] for i in items]
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 <= s <= 1.0 for s in scores)


def test_docker_compose_configures_persistent_sqlite_volume() -> None:
    compose_path = Path(__file__).resolve().parent.parent / "docker-compose.yml"
    content = compose_path.read_text(encoding="utf-8")
    assert "TRUSTLEARN_DB_PATH=/app/data/trustlearn.db" in content
    assert "trustlearn_data:/app/data" in content
    assert "volumes:" in content

"""Integration and contract tests for Official AMYPO API v1 Endpoints."""

from datetime import datetime
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.auth.repository import create_user_account
from backend.db.seed import seed_database
from backend.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _authenticated_admin_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "api_v1_test.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="v1_admin",
        email="v1_admin@example.edu",
        password="AdminTestPass#123",
        role="admin",
        db_path=db_file,
    )
    client.cookies.clear()
    client.headers.pop("X-CSRF-Token", None)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "v1_admin", "password": "AdminTestPass#123"},
    )
    assert login_res.status_code == 200
    client.headers["X-CSRF-Token"] = login_res.json()["csrf_token"]


class TestOfficialApiV1Health:
    """Tests for GET /api/v1/health."""

    def test_health_v1_success(self) -> None:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "trustlearn-backend"
        assert "version" in data


class TestOfficialApiV1Recommend:
    """Tests for POST /api/v1/recommend."""

    def test_valid_recommend_request(self) -> None:
        payload = {
            "student_id": "STU_001",
            "top_k": 5
        }
        response = client.post("/api/v1/recommend", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["student_id"] == "STU_001"
        assert "generated_at" in data
        # Verify generated_at is a valid ISO-8601 timestamp
        gen_time = datetime.fromisoformat(data["generated_at"])
        assert gen_time is not None

        assert len(data["recommendations"]) == 5

        prev_score = 1.1
        for item in data["recommendations"]:
            assert "content_id" in item
            assert "title" in item
            assert "score" in item
            assert "reason" in item
            assert item["content_id"].startswith("CNT_")
            assert 0.0 <= item["score"] <= 1.0
            assert len(item["reason"]) > 10
            assert item["score"] <= prev_score  # Descending order
            prev_score = item["score"]

    def test_recommend_with_context_topic(self) -> None:
        payload = {
            "student_id": "STU_001",
            "top_k": 3,
            "context": {
                "current_topic": "TOPIC_001"
            }
        }
        response = client.post("/api/v1/recommend", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert len(data["recommendations"]) == 3

    def test_recommend_invalid_student(self) -> None:
        payload = {
            "student_id": "STU_INVALID_999",
            "top_k": 5
        }
        response = client.post("/api/v1/recommend", json=payload)
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_recommend_invalid_top_k(self) -> None:
        payload = {
            "student_id": "STU_001",
            "top_k": 0
        }
        response = client.post("/api/v1/recommend", json=payload)
        assert response.status_code == 422  # Pydantic validation error (ge=1)


class TestOfficialApiV1Mastery:
    """Tests for GET /api/v1/students/{student_id}/mastery."""

    def test_valid_student_mastery(self) -> None:
        response = client.get("/api/v1/students/STU_001/mastery")
        assert response.status_code == 200
        data = response.json()

        assert data["student_id"] == "STU_001"
        assert data["student_name"] == "Aarav Sharma"
        assert isinstance(data["primary_weaknesses"], list)
        assert isinstance(data["developing_topics"], list)
        assert isinstance(data["mastered_topics"], list)
        assert isinstance(data["topic_mastery"], list)

        assert len(data["topic_mastery"]) > 0
        for topic_item in data["topic_mastery"]:
            assert "topic_id" in topic_item
            assert "topic_name" in topic_item
            assert "assessment_score" in topic_item
            assert "mastery_level" in topic_item
            assert "questions_attempted" in topic_item
            assert "questions_correct" in topic_item

    def test_mastery_unknown_student(self) -> None:
        response = client.get("/api/v1/students/STU_UNKNOWN_999/mastery")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

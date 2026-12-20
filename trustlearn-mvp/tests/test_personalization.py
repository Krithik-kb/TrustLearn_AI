"""Unit and integration tests for the Explainable Personalization Engine (PS-4)."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.auth.repository import create_user_account
from backend.db.seed import seed_database
from backend.main import app
from backend.services.personalization_service import (
    PersonalizationService,
    StudentNotFoundError,
    InvalidTopKError
)

client = TestClient(app)
service = PersonalizationService()


@pytest.fixture(autouse=True)
def _authenticated_admin_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "pers_test.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="pers_admin",
        email="pers_admin@example.edu",
        password="AdminTestPass#123",
        role="admin",
        db_path=db_file,
    )
    client.cookies.clear()
    client.headers.pop("X-CSRF-Token", None)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "pers_admin", "password": "AdminTestPass#123"},
    )
    assert login_res.status_code == 200
    client.headers["X-CSRF-Token"] = login_res.json()["csrf_token"]


class TestPersonalizationService:
    """Service-level unit tests for PersonalizationService."""

    def test_malformed_duplicate_and_unknown_topic_candidates_are_excluded(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        valid = {
            "content_id": "CNT_VALID",
            "title": "Valid Arrays Resource",
            "topic_id": "TOPIC_001",
            "content_type": "article",
            "difficulty": "beginner",
            "estimated_minutes": "15",
            "description": "Valid arrays introduction.",
            "learning_objective": "Understand arrays.",
            "source_type": "synthetic",
            "source_name": "TrustLearn",
            "source_url": "",
            "synthetic": "true",
        }
        duplicate = dict(valid)
        malformed = {
            "content_id": "",
            "topic_id": "TOPIC_001",
            "title": "Malformed",
        }
        unknown_topic = dict(valid)
        unknown_topic["content_id"] = "CNT_UNKNOWN"
        unknown_topic["topic_id"] = "TOPIC_DOES_NOT_EXIST"

        monkeypatch.setattr(
            "backend.services.personalization_service.list_content",
            lambda **_kwargs: (4, [valid, duplicate, malformed, unknown_topic]),
        )
        response = service.get_recommendations(student_id="STU_001", top_k=5)

        assert response.total_candidates_evaluated == 1
        assert [item.content_id for item in response.recommendations] == ["CNT_VALID"]

    def test_valid_student_recommendations(self) -> None:
        response = service.get_recommendations(student_id="STU_001", top_k=5)
        
        assert response.student_id == "STU_001"
        assert response.student_name == "Aarav Sharma"
        assert len(response.recommendations) == 5
        assert response.total_candidates_evaluated == 50

        # Verify profile summary categorization
        assert isinstance(response.profile_summary.primary_weaknesses, list)
        assert isinstance(response.profile_summary.developing_topics, list)
        assert isinstance(response.profile_summary.mastered_topics, list)

        # Verify recommendation fields and score bounds
        prev_score = 1.1
        for item in response.recommendations:
            assert 0.0 <= item.personalization_score <= 1.0
            assert item.personalization_score <= prev_score  # Assert descending rank
            prev_score = item.personalization_score
            
            assert item.content_id.startswith("CNT_")
            assert item.topic_id.startswith("TOPIC_")
            assert len(item.reason) > 10
            
            # Verify sub-factors presence
            assert 0.0 <= item.factors.topic_relevance <= 1.0
            assert 0.0 <= item.factors.difficulty_fit <= 1.0
            assert 0.0 <= item.factors.prerequisite_relevance <= 1.0
            assert 0.0 <= item.factors.time_fit <= 1.0
            assert 0.0 <= item.factors.preference_match <= 1.0

    def test_top_k_parameter(self) -> None:
        rec_3 = service.get_recommendations(student_id="STU_002", top_k=3)
        assert len(rec_3.recommendations) == 3

        rec_10 = service.get_recommendations(student_id="STU_002", top_k=10)
        assert len(rec_10.recommendations) == 10

    def test_invalid_student_id_raises_exception(self) -> None:
        with pytest.raises(StudentNotFoundError):
            service.get_recommendations(student_id="STU_INVALID_999", top_k=5)

    def test_invalid_top_k_raises_exception(self) -> None:
        with pytest.raises(InvalidTopKError):
            service.get_recommendations(student_id="STU_001", top_k=0)

        with pytest.raises(InvalidTopKError):
            service.get_recommendations(student_id="STU_001", top_k=-5)

    def test_pipeline_determinism(self) -> None:
        run_1 = service.get_recommendations(student_id="STU_003", top_k=5)
        run_2 = service.get_recommendations(student_id="STU_003", top_k=5)

        assert run_1.model_dump() == run_2.model_dump()

    def test_no_trustscore_contamination(self) -> None:
        response = service.get_recommendations(student_id="STU_001", top_k=5)
        dump_str = str(response.model_dump()).lower()
        
        # Verify Personalization Engine strictly does NOT output or compute TrustScore (PS-2 separation)
        assert "trustscore" not in dump_str
        assert "hallucination" not in dump_str


class TestPersonalizationAPI:
    """API endpoint integration tests."""

    def test_get_recommendations_endpoint(self) -> None:
        response = client.get("/recommendations/STU_001?top_k=5")
        assert response.status_code == 200
        data = response.json()
        assert data["student_id"] == "STU_001"
        assert len(data["recommendations"]) == 5

    def test_get_recommendations_not_found(self) -> None:
        response = client.get("/recommendations/STU_99999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_post_recommendations_endpoint(self) -> None:
        payload = {"student_id": "STU_002", "top_k": 4}
        response = client.post("/recommendations", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["student_id"] == "STU_002"
        assert len(data["recommendations"]) == 4

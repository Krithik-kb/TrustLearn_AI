"""Unit, integration, and security audit tests for the M6 Integration Layer."""

import inspect
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.auth.repository import create_user_account
from backend.db.seed import seed_database
from backend.main import app
from backend.services.integration_service import IntegrationService, IntegrationRequest
from backend.services.personalization_service import StudentNotFoundError, ContentNotFoundError

client = TestClient(app)
service = IntegrationService()


@pytest.fixture(autouse=True)
def _authenticated_admin_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "integration_test.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="int_admin",
        email="int_admin@example.edu",
        password="AdminTestPass#123",
        role="admin",
        db_path=db_file,
    )
    client.cookies.clear()
    client.headers.pop("X-CSRF-Token", None)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "int_admin", "password": "AdminTestPass#123"},
    )
    assert login_res.status_code == 200
    client.headers["X-CSRF-Token"] = login_res.json()["csrf_token"]


class TestIntegrationLayer:
    """Unit and integration tests for M6 decision model and signal preservation."""

    def test_case_a_high_personalization_high_trust_ready(self) -> None:
        """Test 1: High personalization + high trust -> READY."""
        req = IntegrationRequest(
            student_id="STU_001",
            content_id="CNT_002",
            claims=["A stack operates on a Last-In-First-Out (LIFO) order."]
        )
        res = service.evaluate_integration(req)

        assert res.personalization.score >= 0.70
        assert res.trust.score >= 70.0
        assert res.integration.status == "READY"
        assert "highly suitable" in res.integration.explanation.lower()

    def test_case_b_high_personalization_low_trust(self) -> None:
        """Test 2: High personalization + low trust -> PERSONALIZED_LOW_TRUST."""
        req = IntegrationRequest(
            student_id="STU_001",
            content_id="CNT_002",
            claims=["Quantum arrays execute matrix multiplication in sub-nanosecond speeds."]
        )
        res = service.evaluate_integration(req)

        assert res.personalization.score >= 0.70
        assert res.trust.score < 70.0
        assert res.integration.status == "PERSONALIZED_LOW_TRUST"
        assert "caution" in res.integration.explanation.lower()
        # Confirm Personalization DOES NOT compensate for low trust
        assert res.trust.score < 50.0

    def test_case_c_low_personalization_high_trust(self) -> None:
        """Test 3: Low personalization + high trust -> TRUSTED_LOW_PERSONALIZATION."""
        # STU_003 has high performance (mastered), so beginner stack content has low personalization
        req = IntegrationRequest(
            student_id="STU_003",
            content_id="CNT_009",  # Foundational beginner content on Arrays
            claims=["Array elements are stored in contiguous memory locations."]
        )
        res = service.evaluate_integration(req)

        assert res.personalization.score < 0.70
        assert res.trust.score >= 70.0
        assert res.integration.status == "TRUSTED_LOW_PERSONALIZATION"
        assert "factually reliable" in res.integration.explanation.lower()

    def test_case_d_low_personalization_low_trust(self) -> None:
        """Test 4: Low personalization + low trust -> LOW_PERSONALIZATION_LOW_TRUST."""
        req = IntegrationRequest(
            student_id="STU_003",
            content_id="CNT_009",
            claims=["Quantum arrays execute matrix multiplication in sub-nanosecond speeds."]
        )
        res = service.evaluate_integration(req)

        assert res.personalization.score < 0.70
        assert res.trust.score < 70.0
        assert res.integration.status == "LOW_PERSONALIZATION_LOW_TRUST"

    def test_case_e_contradiction_warning_preserved(self) -> None:
        """Test 5: Contradicted claim -> CONTRADICTION_WARNING regardless of high personalization score."""
        req = IntegrationRequest(
            student_id="STU_001",
            content_id="CNT_002",  # High personalization for STU_001
            claims=["A stack removes elements in First-In-First-Out order."]  # Contradicted claim
        )
        res = service.evaluate_integration(req)

        assert res.personalization.score >= 0.70  # Personalization is high
        assert res.trust.status == "VERY_LOW_TRUST"
        assert res.integration.status == "CONTRADICTION_WARNING"
        assert "critical warning" in res.integration.explanation.lower()
        assert "must not override" in res.integration.explanation.lower()

    def test_case_f_claim_data_unavailable(self) -> None:
        """Test 6: No claims -> CLAIM_DATA_UNAVAILABLE state preserved."""
        req = IntegrationRequest(
            student_id="STU_001",
            content_id="CNT_002",
            claims=[]
        )
        res = service.evaluate_integration(req)

        assert res.trust.status == "CLAIM_DATA_UNAVAILABLE"
        assert res.integration.status == "CLAIM_DATA_UNAVAILABLE"
        assert "cannot be verified" in res.integration.explanation.lower()

    def test_determinism(self) -> None:
        """Test 7: Determinism check."""
        req = IntegrationRequest(
            student_id="STU_001",
            content_id="CNT_002",
            claims=["A stack operates on a Last-In-First-Out (LIFO) order."]
        )
        res1 = service.evaluate_integration(req)
        res2 = service.evaluate_integration(req)

        assert res1.model_dump() == res2.model_dump()

    def test_invalid_student_or_content_raises_exception(self) -> None:
        """Test 8: Schema validation and error handling."""
        with pytest.raises(StudentNotFoundError):
            service.evaluate_integration(IntegrationRequest(student_id="STU_99999", content_id="CNT_002"))

        with pytest.raises(ContentNotFoundError):
            service.evaluate_integration(IntegrationRequest(student_id="STU_001", content_id="CNT_99999"))

    def test_ps4_independence(self) -> None:
        """Test 9: PS-4 independence (Changing trust inputs does not alter personalization score)."""
        req1 = IntegrationRequest(student_id="STU_001", content_id="CNT_002", claims=["A stack is LIFO."])
        req2 = IntegrationRequest(student_id="STU_001", content_id="CNT_002", claims=["A stack is quantum."])

        res1 = service.evaluate_integration(req1)
        res2 = service.evaluate_integration(req2)

        # Personalization score must be 100% identical
        assert res1.personalization.score == res2.personalization.score
        assert res1.personalization.factors.model_dump() == res2.personalization.factors.model_dump()
        # But trust score differs
        assert res1.trust.score != res2.trust.score

    def test_ps2_trustscore_independence(self) -> None:
        """Test 10: TrustScore independence (Changing student_id does not alter TrustScore)."""
        req1 = IntegrationRequest(student_id="STU_001", content_id="CNT_002", claims=["A stack is LIFO."])
        req2 = IntegrationRequest(student_id="STU_003", content_id="CNT_002", claims=["A stack is LIFO."])

        res1 = service.evaluate_integration(req1)
        res2 = service.evaluate_integration(req2)

        # Trust score must be 100% identical
        assert res1.trust.score == res2.trust.score
        assert res1.trust.status == res2.trust.status
        # But personalization score differs based on student profile
        assert res1.personalization.score != res2.personalization.score


class TestIntegrationSecurityAudit:
    """Security and Anti-Data-Leakage Isolation Audit Tests."""

    def test_anti_data_leakage_assurance(self) -> None:
        """Test 11: Verify Integration Service code does NOT reference or load verification_benchmark.csv."""
        source_code = inspect.getsource(IntegrationService)
        assert "verification_benchmark" not in source_code
        assert "expected_label" not in source_code
        assert "benchmark" not in source_code


class TestIntegrationAPI:
    """API Endpoint integration tests for POST /integrate."""

    def test_post_integrate_endpoint_success(self) -> None:
        payload = {
            "student_id": "STU_001",
            "content_id": "CNT_002",
            "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."]
        }
        response = client.post("/integrate", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["student_id"] == "STU_001"
        assert data["content_id"] == "CNT_002"
        assert data["content_type"] == "article"
        assert data["integration"]["status"] == "READY"
        assert data["personalization"]["score"] >= 0.70
        assert data["trust"]["score"] >= 70.0

    def test_post_integrate_endpoint_not_found(self) -> None:
        payload = {
            "student_id": "STU_INVALID",
            "content_id": "CNT_002"
        }
        response = client.post("/integrate", json=payload)
        assert response.status_code == 404

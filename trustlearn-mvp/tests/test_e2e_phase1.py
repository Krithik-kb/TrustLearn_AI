"""End-to-End Phase 1 Validation Tests for TrustLearn MVP."""

import csv
import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.auth.repository import create_user_account
from backend.db.seed import seed_database
from backend.main import app

client = TestClient(app)
DATASETS_DIR = os.path.join(os.path.dirname(__file__), "..", "datasets")


@pytest.fixture(autouse=True)
def _authenticated_admin_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "e2e_phase1_test.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="e2e_admin",
        email="e2e_admin@example.edu",
        password="AdminTestPass#123",
        role="admin",
        db_path=db_file,
    )
    client.cookies.clear()
    client.headers.pop("X-CSRF-Token", None)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "e2e_admin", "password": "AdminTestPass#123"},
    )
    assert login_res.status_code == 200
    client.headers["X-CSRF-Token"] = login_res.json()["csrf_token"]


def _load_all_student_ids() -> list[str]:
    with open(os.path.join(DATASETS_DIR, "students.csv"), encoding="utf-8") as f:
        return [row["student_id"] for row in csv.DictReader(f)]


class TestPhase1EndToEnd:
    """End-to-end validation across students, recommendations, ranking, and verification."""

    def test_all_35_students_supported_end_to_end(self) -> None:
        """All 35 students in students.csv work across mastery, rank, and recommend without substitution."""
        student_ids = _load_all_student_ids()
        assert len(student_ids) == 35

        candidates = [
            {
                "content_id": "CNT_002",
                "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."],
            },
            {
                "content_id": "CNT_009",
                "claims": ["Array elements are stored in contiguous memory locations."],
            },
            {
                "content_id": "CNT_012",
                "claims": ["Array elements are stored in contiguous memory locations."],
            },
            {
                "content_id": "CNT_026",
                "claims": ["Hash tables provide O(1) average time complexity for lookups."],
            },
        ]

        for sid in student_ids:
            r_mastery = client.get(f"/api/v1/students/{sid}/mastery")
            assert r_mastery.status_code == 200
            assert r_mastery.json()["student_id"] == sid

            r_rank = client.post("/rank", json={"student_id": sid, "candidates": candidates, "top_k": 4})
            assert r_rank.status_code == 200
            rank_data = r_rank.json()
            assert rank_data["student_id"] == sid
            assert len(rank_data["ranked_resources"]) == 4
            for item in rank_data["ranked_resources"]:
                assert item["content_type"] in {"article", "tutorial", "video", "practice", "quiz"}
                assert 0.0 <= item["trust_score"] <= 100.0
                assert 0.0 <= item["personalization_score"] <= 1.0

            r_rec = client.post("/api/v1/recommend", json={"student_id": sid, "top_k": 3})
            assert r_rec.status_code == 200
            assert r_rec.json()["student_id"] == sid

    def test_invalid_student_returns_404_without_fallback(self) -> None:
        """Invalid student_id returns 404 across all student-scoped endpoints."""
        assert client.get("/api/v1/students/STU_INVALID/mastery").status_code == 404
        assert (
            client.post(
                "/rank",
                json={"student_id": "STU_INVALID", "candidates": [{"content_id": "CNT_002", "claims": []}]},
            ).status_code
            == 404
        )
        assert client.post("/api/v1/recommend", json={"student_id": "STU_INVALID", "top_k": 3}).status_code == 404

    def test_rank_four_states_explainability_fields(self) -> None:
        """POST /rank returns complete explainability fields across all four core integration states."""
        scenarios = {
            "READY": ("CNT_002", ["A stack operates on a Last-In-First-Out (LIFO) order."]),
            "CONTRADICTION_WARNING": ("CNT_002", ["A stack removes elements in First-In-First-Out order."]),
            "PERSONALIZED_LOW_TRUST": ("CNT_002", ["Quantum arrays execute matrix multiplication in sub-nanosecond speeds."]),
            "CLAIM_DATA_UNAVAILABLE": ("CNT_005", []),
        }

        for expected_status, (cid, claims) in scenarios.items():
            resp = client.post(
                "/rank",
                json={"student_id": "STU_001", "candidates": [{"content_id": cid, "claims": claims}]},
            )
            assert resp.status_code == 200
            item = resp.json()["ranked_resources"][0]
            assert item["integration_status"] == expected_status

            detail = item["integration_detail"]
            assert "semantic_similarity" in detail["personalization"]["factors"]
            assert detail["integration"]["decision_basis"]
            assert detail["integration"]["explanation"]
            if claims:
                assert len(detail["trust"]["claim_results"]) == 1
                claim_res = detail["trust"]["claim_results"][0]
                assert "trust_score" in claim_res
                assert "contradiction_penalty" in claim_res
            else:
                assert detail["trust"]["claim_results"] == []

    def test_verify_v1_and_legacy_consistency(self) -> None:
        """POST /verify and POST /api/v1/verify produce consistent outcomes and reject blank inputs."""
        cases = [
            ("SUPPORTED", "trustworthy", "A stack operates on a Last-In-First-Out (LIFO) order."),
            ("CONTRADICTED", "fabricated", "A stack removes elements in First-In-First-Out order."),
            (
                "PARTIALLY_SUPPORTED",
                "partially_reliable",
                "Hash tables guarantee O(1) lookup time under all circumstances without exception.",
            ),
            (
                "INSUFFICIENT_EVIDENCE",
                "unverifiable",
                "Quantum arrays execute matrix multiplication in sub-nanosecond speeds.",
            ),
        ]

        for expected_label, expected_verdict, text in cases:
            r_leg = client.post("/verify", json={"claim": text})
            r_v1 = client.post("/api/v1/verify", json={"response_text": text})
            assert r_leg.status_code == 200
            assert r_v1.status_code == 200
            assert r_leg.json()["predicted_label"] == expected_label
            assert r_v1.json()["verdict"] == expected_verdict

        assert client.post("/verify", json={"claim": "   "}).status_code == 400
        assert client.post("/api/v1/verify", json={"response_text": "   "}).status_code == 400

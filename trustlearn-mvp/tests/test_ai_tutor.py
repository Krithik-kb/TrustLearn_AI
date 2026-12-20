"""Tests for the Retrieval-Grounded Verified AI Tutor (auth, RBAC, pre-delivery gate, persistence)."""

from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.config import DB_PATH_ENV_VAR, SCHEMA_VERSION
from backend.db.connection import db_session
from backend.db.schema import get_schema_version
from backend.db.seed import seed_database
from backend.main import app
from backend.schemas.api_v1 import PreDeliveryPolicyV1, PreDeliveryVerifyResponseV1


def _setup_tutor_clients(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "tutor_test.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="stu001_tutor",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        email="stu001_tutor@example.edu",
        db_path=db_file,
    )
    create_user_account(
        username="stu002_tutor",
        password="StudentPass#002",
        role="student",
        student_id="STU_002",
        email="stu002_tutor@example.edu",
        db_path=db_file,
    )

    anon = TestClient(app)
    stu1 = TestClient(app)
    r1 = stu1.post(
        "/api/v1/auth/login",
        json={"username": "stu001_tutor", "password": "StudentPass#001"},
    )
    assert r1.status_code == 200
    stu1.headers["X-CSRF-Token"] = r1.json()["csrf_token"]
    return db_file, anon, stu1


def test_tutor_auth_rbac_personalization_pre_delivery_and_persistence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file, anon, stu1 = _setup_tutor_clients(tmp_path, monkeypatch)
    assert SCHEMA_VERSION == 10
    assert get_schema_version(db_file) == 10

    # Unauthenticated blocked
    assert anon.get("/api/v1/students/STU_001/tutor/messages").status_code == 401
    assert (
        anon.post(
            "/api/v1/students/STU_001/tutor/messages",
            json={"message": "Explain stacks", "intent": "explanation"},
        ).status_code
        == 401
    )

    # Cross-student access blocked with 403
    assert stu1.get("/api/v1/students/STU_002/tutor/messages").status_code == 403
    assert (
        stu1.post(
            "/api/v1/students/STU_002/tutor/messages",
            json={"message": "Explain stacks", "intent": "explanation"},
        ).status_code
        == 403
    )

    # Valid grounded question -> passes through pre-delivery verification gate
    res = stu1.post(
        "/api/v1/students/STU_001/tutor/messages",
        json={
            "message": "How does a stack push and pop in LIFO order?",
            "topic_id": "TOPIC_007",
            "intent": "explanation",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["personalization_summary"]["mode"] == "retrieval_grounded_offline"
    assert body["personalization_summary"]["resolved_topic_id"] == "TOPIC_007"
    tutor_msg = body["tutor_message"]
    assert tutor_msg["verification_request_id"]
    assert tutor_msg["release_decision"] in {"RELEASE", "REVIEW"}
    assert tutor_msg["verification_report"]["request_id"] == tutor_msg["verification_request_id"]
    assert len(tutor_msg["sources"]) >= 1
    assert "correct_option" not in tutor_msg["message_text"]

    # Confirm pre-delivery audit row was recorded
    with db_session(db_file) as conn:
        pd_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM pre_delivery_verifications WHERE source_system = 'trustlearn_ai_tutor';"
        ).fetchone()["cnt"]
        assert pd_cnt == 1

    # Conversation history persists for STU_001
    hist = stu1.get("/api/v1/students/STU_001/tutor/messages").json()
    assert hist["total"] == 2
    assert hist["messages"][0]["role"] == "student"
    assert hist["messages"][1]["role"] == "tutor"

    # Off-topic query discloses unavailable source material honestly
    off_res = stu1.post(
        "/api/v1/students/STU_001/tutor/messages",
        json={
            "message": "Explain quantum entanglement in magnetic tape drives",
            "intent": "explanation",
        },
    )
    assert off_res.status_code == 201
    off_msg = off_res.json()["tutor_message"]
    assert off_msg["release_decision"] in {"REVIEW", "BLOCK"}

    # Category 1: Website navigation & platform help
    nav_res = stu1.post(
        "/api/v1/students/STU_001/tutor/messages",
        json={
            "message": "How do I verify a PDF?",
            "intent": "explanation",
        },
    )
    assert nav_res.status_code == 201
    nav_body = nav_res.json()
    assert nav_body["personalization_summary"]["query_category"] == "navigation_help"
    assert "Verify Content" in nav_body["tutor_message"]["message_text"]
    assert "Document (PDF/DOCX/TXT)" in nav_body["tutor_message"]["message_text"]

    # Category 3: Personalized learning guidance
    pers_res = stu1.post(
        "/api/v1/students/STU_001/tutor/messages",
        json={
            "message": "What should I study next based on my weak topics?",
            "intent": "explanation",
        },
    )
    assert pers_res.status_code == 201
    pers_body = pers_res.json()
    assert pers_body["personalization_summary"]["query_category"] == "personalized_guidance"
    assert "Recommended Next Resource" in pers_body["tutor_message"]["message_text"]
    assert "Why Recommended" in pers_body["tutor_message"]["message_text"]

    # Clear history works
    del_res = stu1.delete("/api/v1/students/STU_001/tutor/messages")
    assert del_res.status_code == 200
    assert stu1.get("/api/v1/students/STU_001/tutor/messages").json()["total"] == 0


def test_tutor_withholds_blocked_content_when_pre_delivery_returns_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, stu1 = _setup_tutor_clients(tmp_path, monkeypatch)

    import backend.services.tutor_service as ts

    def _fake_blocked_pre_delivery(_req):
        return PreDeliveryVerifyResponseV1(
            reliability_score=15.0,
            hallucination_probability=0.88,
            confidence=0.90,
            factual_consistency=0.0,
            source_credibility=0.85,
            verdict="fabricated",
            flagged_spans=[],
            claim_details=[],
            claims_evaluated=1,
            issues=["Contradicted claim detected."],
            correction_recommendations=["Use LIFO semantics."],
            explanation="Blocked for contradiction.",
            request_id="pdv_blocked_test",
            source_system="trustlearn_ai_tutor",
            content_key="tutor_STU_001_TOPIC_007",
            version=1,
            release_decision="BLOCK",
            released=False,
            regeneration_requested=True,
            policy_applied=PreDeliveryPolicyV1(),
            created_at="2026-12-17T00:00:00+00:00",
            duplicate=False,
        )

    monkeypatch.setattr(ts, "run_pre_delivery_verification", _fake_blocked_pre_delivery)

    res = stu1.post(
        "/api/v1/students/STU_001/tutor/messages",
        json={
            "message": "Explain stacks",
            "topic_id": "TOPIC_007",
            "intent": "explanation",
        },
    )
    assert res.status_code == 201
    tutor_msg = res.json()["tutor_message"]
    assert tutor_msg["release_decision"] == "BLOCK"
    assert tutor_msg["released"] is False
    assert "withheld by TrustLearn Pre-Delivery Verification (BLOCK)" in tutor_msg["message_text"]
    assert tutor_msg["verification_report"]["verdict"] == "fabricated"

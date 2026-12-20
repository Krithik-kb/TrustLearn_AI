"""Phase 1 backend stabilisation tests: SQLite mastery, assessments, adaptive loop, PS-2 evidence, source_context, and RBAC."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.config import SCHEMA_VERSION
from backend.db.connection import db_session
from backend.db.schema import get_schema_version
from backend.db.seed import seed_database
from backend.main import app


def _setup_clients(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, TestClient, TestClient]:
    db_file = tmp_path / "phase1_stab.db"
    monkeypatch.setenv("TRUSTLEARN_DB_PATH", str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="p1_stu001",
        email="p1_stu001@example.edu",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        db_path=db_file,
    )
    create_user_account(
        username="p1_admin",
        email="p1_admin@example.edu",
        password="AdminPass#001",
        role="admin",
        db_path=db_file,
    )

    stu_client = TestClient(app)
    r_stu = stu_client.post("/api/v1/auth/login", json={"username": "p1_stu001", "password": "StudentPass#001"})
    assert r_stu.status_code == 200
    stu_client.headers["X-CSRF-Token"] = r_stu.json()["csrf_token"]

    adm_client = TestClient(app)
    r_adm = adm_client.post("/api/v1/auth/login", json={"username": "p1_admin", "password": "AdminPass#001"})
    assert r_adm.status_code == 200
    adm_client.headers["X-CSRF-Token"] = r_adm.json()["csrf_token"]

    return db_file, stu_client, adm_client


def test_sqlite_mastery_assessment_and_adaptive_recommendation_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file, stu_client, _ = _setup_clients(tmp_path, monkeypatch)
    assert SCHEMA_VERSION == 10
    assert get_schema_version(db_file) == 10

    # 1. Baseline mastery from SQLite
    m_before = stu_client.get("/api/v1/students/STU_001/mastery").json()
    weak_topics = m_before["primary_weaknesses"]
    assert len(weak_topics) > 0
    target_weak_topic = weak_topics[0]

    # 2. Baseline recommendations
    rec_before = stu_client.post("/api/v1/recommend", json={"student_id": "STU_001", "top_k": 5}).json()
    before_ids = [r["content_id"] for r in rec_before["recommendations"]]

    # Fetch real questions for target_weak_topic (never exposes correct_option)
    q_res = stu_client.get(f"/api/v1/topics/{target_weak_topic}/questions")
    assert q_res.status_code == 200
    questions = q_res.json()["questions"]
    assert len(questions) >= 3
    assert all("correct_option" not in q for q in questions)

    # Look up correct answers in SQLite for deterministic test submission
    from backend.db.connection import db_session
    with db_session(db_file) as conn:
        rows = conn.execute(
            "SELECT question_id, correct_option FROM questions WHERE topic_id = ?;",
            (target_weak_topic,),
        ).fetchall()
    correct_answers = [
        {"question_id": r["question_id"], "selected_option": r["correct_option"]}
        for r in rows
    ]

    # 3. Validation errors (client-submitted score rejected, unknown topic 404)
    assert (
        stu_client.post(
            "/api/v1/students/STU_001/assessments",
            json={"topic_id": target_weak_topic, "questions_attempted": 5, "questions_correct": 6},
        ).status_code
        == 422
    )
    assert (
        stu_client.post(
            "/api/v1/students/STU_001/assessments",
            json={"topic_id": "TOPIC_UNKNOWN", "answers": correct_answers},
        ).status_code
        == 404
    )

    # 4. Submit 2 server-graded assessments with idempotency_key to lift weak topic into mastery (>= 80%)
    res1 = stu_client.post(
        "/api/v1/students/STU_001/assessments",
        json={
            "topic_id": target_weak_topic,
            "answers": correct_answers,
            "idempotency_key": "quiz-1",
        },
    )
    assert res1.status_code == 201
    b1 = res1.json()
    assert b1["duplicate"] is False
    assert b1["assessment_score"] == 100.0
    assert b1["updated_mastery_score"] > (b1["previous_mastery_score"] or 0.0)

    # Duplicate replay with same idempotency_key must not double-update
    res_dup = stu_client.post(
        "/api/v1/students/STU_001/assessments",
        json={
            "topic_id": target_weak_topic,
            "answers": correct_answers,
            "idempotency_key": "quiz-1",
        },
    )
    assert res_dup.status_code == 201
    assert res_dup.json()["duplicate"] is True
    assert res_dup.json()["assessment_id"] == b1["assessment_id"]

    # Second assessment pushes topic >= 80% (mastery)
    res2 = stu_client.post(
        "/api/v1/students/STU_001/assessments",
        json={
            "topic_id": target_weak_topic,
            "answers": correct_answers,
            "idempotency_key": "quiz-2",
        },
    )
    assert res2.status_code == 201
    assert res2.json()["updated_mastery_level"] == "mastery"

    # 5. Mastery endpoint reflects persisted SQLite update + engagement event logged
    m_after = stu_client.get("/api/v1/students/STU_001/mastery").json()
    assert target_weak_topic in m_after["mastered_topics"]
    assert target_weak_topic not in m_after["primary_weaknesses"]

    hist = stu_client.get("/api/v1/students/STU_001/assessments").json()
    assert hist["total"] == 2

    events = stu_client.get("/api/v1/students/STU_001/engagement-events?event_type=quiz_attempted").json()
    assert events["total"] == 2

    # 6. Recommendations update after SQLite mastery change
    rec_after = stu_client.post("/api/v1/recommend", json={"student_id": "STU_001", "top_k": 5}).json()
    after_ids = [r["content_id"] for r in rec_after["recommendations"]]
    assert after_ids != before_ids

    # 7. Unsafe contradicted content remains suppressed in /rank
    rank_res = stu_client.post(
        "/rank",
        json={
            "student_id": "STU_001",
            "candidates": [
                {"content_id": "CNT_002", "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."]},
                {"content_id": "CNT_009", "claims": ["A stack operates on a First-In-First-Out (FIFO) order."]},
            ],
        },
    )
    assert rank_res.status_code == 200
    ranked = rank_res.json()["ranked_resources"]
    assert ranked[0]["content_id"] == "CNT_002"
    assert ranked[1]["integration_status"] == "CONTRADICTION_WARNING"


def test_ps2_supported_evidence_provenance_and_source_context_fix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _setup_clients(tmp_path, monkeypatch)
    client = TestClient(app)

    # 1. SUPPORTED claim returns traceable evidence in claim_details
    res_sup = client.post(
        "/api/v1/verify",
        json={"response_text": "A stack operates on a Last-In-First-Out (LIFO) order."},
    )
    assert res_sup.status_code == 200
    sup_data = res_sup.json()
    assert sup_data["verdict"] == "trustworthy"
    assert len(sup_data["claim_details"]) == 1
    detail = sup_data["claim_details"][0]
    assert detail["label"] == "SUPPORTED"
    assert len(detail["evidence"]) >= 1
    ev = detail["evidence"][0]
    assert ev["evidence_id"].startswith("EVD_")
    assert ev["evidence_text"]
    assert ev["source_name"]
    assert ev["source_authority"]

    # 2. Domain metadata source_context must NOT boost an unverifiable claim
    unrelated = "Quantum entanglement accelerates magnetic tape backup speeds in enterprise data structures."
    res_domain = client.post(
        "/api/v1/verify",
        json={"response_text": unrelated, "source_context": "Computer Science - Data Structures"},
    )
    assert res_domain.status_code == 200
    d_data = res_domain.json()
    assert d_data["verdict"] == "unverifiable"
    assert d_data["flagged_spans"][0]["label"] == "INSUFFICIENT_EVIDENCE"

    # 3. Partial domain-topic overlap in source_context must NOT boost unrelated claim
    res_misleading = client.post(
        "/api/v1/verify",
        json={
            "response_text": "Data structures always guarantee zero latency in quantum networks.",
            "source_context": "Data structures organize elements in computer science memory.",
        },
    )
    assert res_misleading.status_code == 200
    assert res_misleading.json()["verdict"] == "unverifiable"


def test_rbac_on_legacy_and_assessment_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, stu_client, _ = _setup_clients(tmp_path, monkeypatch)
    anon = TestClient(app)

    # Unauthenticated access rejected with 401
    assert anon.post("/rank", json={"student_id": "STU_001", "candidates": []}).status_code == 401
    assert anon.post("/integrate", json={"student_id": "STU_001", "content_id": "CNT_001"}).status_code == 401
    assert anon.get("/recommendations/STU_001").status_code == 401
    assert anon.post("/recommendations", json={"student_id": "STU_001", "top_k": 3}).status_code == 401
    assert (
        anon.post(
            "/api/v1/students/STU_001/assessments",
            json={"topic_id": "TOPIC_001", "answers": [{"question_id": "Q_001", "selected_option": "A"}]},
        ).status_code
        == 401
    )

    # Cross-student access rejected with 403
    assert stu_client.get("/recommendations/STU_002").status_code == 403
    assert stu_client.post("/recommendations", json={"student_id": "STU_002", "top_k": 3}).status_code == 403
    assert stu_client.post("/integrate", json={"student_id": "STU_002", "content_id": "CNT_001"}).status_code == 403
    assert stu_client.post("/rank", json={"student_id": "STU_002", "candidates": []}).status_code == 403
    assert (
        stu_client.post(
            "/api/v1/students/STU_002/assessments",
            json={"topic_id": "TOPIC_001", "answers": [{"question_id": "Q_001", "selected_option": "A"}]},
        ).status_code
        == 403
    )

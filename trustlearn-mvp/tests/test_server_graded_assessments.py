"""Tests for curated question-bank seeding, answer-key protection, and server-side grading."""

from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.config import DB_PATH_ENV_VAR
from backend.db.connection import db_session
from backend.db.seed import seed_database
from backend.main import app


def _setup_clients(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "server_graded_test.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="stu001_sg",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        email="stu001_sg@example.edu",
        db_path=db_file,
    )
    create_user_account(
        username="stu002_sg",
        password="StudentPass#002",
        role="student",
        student_id="STU_002",
        email="stu002_sg@example.edu",
        db_path=db_file,
    )

    anon = TestClient(app)
    stu1 = TestClient(app)
    r1 = stu1.post("/api/v1/auth/login", json={"username": "stu001_sg", "password": "StudentPass#001"})
    assert r1.status_code == 200
    stu1.headers["X-CSRF-Token"] = r1.json()["csrf_token"]
    return db_file, anon, stu1


def test_questions_seeded_for_all_12_topics_and_answer_keys_never_exposed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file, anon, stu1 = _setup_clients(tmp_path, monkeypatch)

    # Unauthenticated access is blocked
    assert anon.get("/api/v1/topics/TOPIC_001/questions").status_code == 401
    assert stu1.get("/api/v1/topics/TOPIC_UNKNOWN/questions").status_code == 404

    with db_session(db_file) as conn:
        total_q = conn.execute("SELECT COUNT(*) AS cnt FROM questions;").fetchone()["cnt"]
        assert total_q == 36
        distinct_topics = conn.execute("SELECT COUNT(DISTINCT topic_id) AS cnt FROM questions;").fetchone()["cnt"]
        assert distinct_topics == 12

    for idx in range(1, 13):
        tid = f"TOPIC_{idx:03d}"
        res = stu1.get(f"/api/v1/topics/{tid}/questions")
        assert res.status_code == 200
        body = res.json()
        assert body["topic_id"] == tid
        assert body["total"] == 3
        for q in body["questions"]:
            assert "correct_option" not in q
            assert "explanation" not in q
            assert set(q["options"].keys()) == {"A", "B", "C", "D"}
            assert q["synthetic"] is False


def test_server_side_grading_rejects_tampering_and_updates_mastery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file, _, stu1 = _setup_clients(tmp_path, monkeypatch)

    with db_session(db_file) as conn:
        perf_row = conn.execute(
            "SELECT topic_id, assessment_score FROM student_topic_performance WHERE student_id = 'STU_001' ORDER BY topic_id ASC LIMIT 1;"
        ).fetchone()
        assert perf_row is not None
        target_topic = str(perf_row["topic_id"])
        prev_mastery = float(perf_row["assessment_score"])

        q_rows = conn.execute(
            "SELECT question_id, correct_option FROM questions WHERE topic_id = ? ORDER BY question_id ASC;",
            (target_topic,),
        ).fetchall()
        other_q = conn.execute(
            "SELECT question_id, correct_option FROM questions WHERE topic_id != ? LIMIT 1;",
            (target_topic,),
        ).fetchone()

    # Reject client-supplied counts/scores (extra='forbid')
    assert (
        stu1.post(
            "/api/v1/students/STU_001/assessments",
            json={
                "topic_id": target_topic,
                "answers": [{"question_id": q_rows[0]["question_id"], "selected_option": "A"}],
                "questions_correct": 99,
            },
        ).status_code
        == 422
    )

    # Reject invalid question ID, duplicate question ID, unrelated topic, invalid option, empty answers
    assert (
        stu1.post(
            "/api/v1/students/STU_001/assessments",
            json={"topic_id": target_topic, "answers": [{"question_id": "Q_BAD", "selected_option": "A"}]},
        ).status_code
        == 422
    )
    assert (
        stu1.post(
            "/api/v1/students/STU_001/assessments",
            json={
                "topic_id": target_topic,
                "answers": [
                    {"question_id": q_rows[0]["question_id"], "selected_option": "A"},
                    {"question_id": q_rows[0]["question_id"], "selected_option": "B"},
                ],
            },
        ).status_code
        == 422
    )
    assert (
        stu1.post(
            "/api/v1/students/STU_001/assessments",
            json={
                "topic_id": target_topic,
                "answers": [{"question_id": other_q["question_id"], "selected_option": other_q["correct_option"]}],
            },
        ).status_code
        == 422
    )
    assert (
        stu1.post(
            "/api/v1/students/STU_001/assessments",
            json={"topic_id": target_topic, "answers": [{"question_id": q_rows[0]["question_id"], "selected_option": "E"}]},
        ).status_code
        == 422
    )
    assert (
        stu1.post(
            "/api/v1/students/STU_001/assessments",
            json={"topic_id": target_topic, "answers": []},
        ).status_code
        == 422
    )

    # Cross-student access blocked with 403
    assert (
        stu1.post(
            "/api/v1/students/STU_002/assessments",
            json={
                "topic_id": target_topic,
                "answers": [{"question_id": q_rows[0]["question_id"], "selected_option": "A"}],
            },
        ).status_code
        == 403
    )

    # Submit 2 correct + 1 wrong answer -> 2/3 = 66.7%
    wrong_opt = "D" if q_rows[2]["correct_option"] != "D" else "A"
    sub_res = stu1.post(
        "/api/v1/students/STU_001/assessments",
        json={
            "topic_id": target_topic,
            "answers": [
                {"question_id": q_rows[0]["question_id"], "selected_option": q_rows[0]["correct_option"]},
                {"question_id": q_rows[1]["question_id"], "selected_option": q_rows[1]["correct_option"]},
                {"question_id": q_rows[2]["question_id"], "selected_option": wrong_opt},
            ],
            "idempotency_key": "sg-check-1",
        },
    )
    assert sub_res.status_code == 201
    data = sub_res.json()
    assert data["questions_attempted"] == 3
    assert data["questions_correct"] == 2
    assert data["assessment_score"] == 66.7
    expected_mastery = round((0.40 * prev_mastery) + (0.60 * 66.7), 1)
    assert data["updated_mastery_score"] == expected_mastery
    assert len(data["question_results"]) == 3
    assert data["question_results"][0]["is_correct"] is True
    assert data["question_results"][2]["is_correct"] is False
    assert data["question_results"][2]["correct_option"] == q_rows[2]["correct_option"]
    assert data["question_results"][2]["explanation"]

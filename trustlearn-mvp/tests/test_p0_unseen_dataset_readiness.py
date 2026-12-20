"""Regression tests for P0 Unseen-Dataset Readiness & Tutor Policy Separation."""

import csv
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.config import DATASETS_DIR_ENV_VAR, DB_PATH_ENV_VAR, get_datasets_dir
from backend.db.connection import db_session
from backend.db.seed import seed_database
from backend.main import app
from backend.schemas.api_v1 import PreDeliveryPolicyV1, PreDeliveryVerifyResponseV1
from backend.services.content_representation_service import ContentRepresentationService
from backend.services.evidence_retriever import SubjectAwareEvidenceRetriever
from backend.services.personalization_service import PersonalizationService


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _create_unseen_dataset_dir(base_dir: Path, content_count: int = 65) -> Path:
    ds = base_dir / "unseen_datasets"
    ds.mkdir(parents=True, exist_ok=True)

    _write_csv(
        ds / "topics.csv",
        ["topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"],
        [
            {
                "topic_id": "BIO_001",
                "topic_name": "Cell Biology",
                "subject": "Biology",
                "description": "Eukaryotic cell organelles and mitochondria ATP synthesis",
                "difficulty": "beginner",
                "prerequisite_topic_ids": "",
            },
            {
                "topic_id": "BIO_002",
                "topic_name": "Genetics",
                "subject": "Biology",
                "description": "DNA replication and Mendelian inheritance",
                "difficulty": "intermediate",
                "prerequisite_topic_ids": "BIO_001",
            },
        ],
    )

    _write_csv(
        ds / "students.csv",
        [
            "student_id",
            "name",
            "course",
            "semester",
            "overall_score",
            "learning_preference",
            "time_available_minutes",
            "programming_experience",
            "synthetic",
        ],
        [
            {
                "student_id": "EVAL_STU_01",
                "name": "Evaluator Student",
                "course": "BSc Biology",
                "semester": 1,
                "overall_score": 45.0,
                "learning_preference": "video",
                "time_available_minutes": 30,
                "programming_experience": "beginner",
                "synthetic": "true",
            }
        ],
    )

    _write_csv(
        ds / "student_topic_performance.csv",
        [
            "student_id",
            "topic_id",
            "assessment_score",
            "mastery_level",
            "questions_attempted",
            "questions_correct",
        ],
        [
            {
                "student_id": "EVAL_STU_01",
                "topic_id": "BIO_001",
                "assessment_score": 40.0,
                "mastery_level": "weakness",
                "questions_attempted": 5,
                "questions_correct": 2,
            },
            {
                "student_id": "EVAL_STU_01",
                "topic_id": "BIO_002",
                "assessment_score": 85.0,
                "mastery_level": "mastery",
                "questions_attempted": 5,
                "questions_correct": 4,
            },
        ],
    )

    content_rows = []
    for i in range(1, content_count + 1):
        cid = f"CNT_{i:03d}"
        if i == content_count:
            # Place the ideal match beyond index 50 (e.g. CNT_065)
            content_rows.append(
                {
                    "content_id": cid,
                    "title": "Mitochondria ATP Synthesis Video",
                    "topic_id": "BIO_001",
                    "content_type": "video",
                    "difficulty": "beginner",
                    "estimated_minutes": 25,
                    "description": "Detailed guide to mitochondria and ATP synthesis in eukaryotic cells",
                    "learning_objective": "Understand ATP production",
                    "source_type": "university_course",
                    "source_name": "OpenBio",
                    "source_url": "https://example.edu/bio",
                    "synthetic": "true",
                }
            )
        else:
            content_rows.append(
                {
                    "content_id": cid,
                    "title": f"Advanced Genetics Module {i}",
                    "topic_id": "BIO_002",
                    "content_type": "article",
                    "difficulty": "advanced",
                    "estimated_minutes": 120,
                    "description": "Advanced genetics module",
                    "learning_objective": "Genetics",
                    "source_type": "university_course",
                    "source_name": "OpenBio",
                    "source_url": "https://example.edu/gen",
                    "synthetic": "true",
                }
            )
    _write_csv(
        ds / "learning_content.csv",
        [
            "content_id",
            "title",
            "topic_id",
            "content_type",
            "difficulty",
            "estimated_minutes",
            "description",
            "learning_objective",
            "source_type",
            "source_name",
            "source_url",
            "synthetic",
        ],
        content_rows,
    )

    _write_csv(
        ds / "evidence.csv",
        ["evidence_id", "topic_id", "claim", "evidence_text", "source_name", "source_type", "source_url", "source_authority", "synthetic"],
        [
            {
                "evidence_id": "EVD_EVAL_001",
                "topic_id": "BIO_001",
                "claim": "Mitochondria generate ATP via oxidative phosphorylation.",
                "evidence_text": "Mitochondria generate ATP in eukaryotic cells via oxidative phosphorylation.",
                "source_name": "OpenBio Reference",
                "source_type": "textbook",
                "source_url": "https://example.edu/bio-ref",
                "source_authority": "high",
                "synthetic": "true",
            }
        ],
    )
    return ds


def test_datasets_dir_override_and_over_50_catalogue_no_penalty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ds_dir = _create_unseen_dataset_dir(tmp_path, content_count=65)
    db_file = tmp_path / "eval.db"

    monkeypatch.setenv(DATASETS_DIR_ENV_VAR, str(ds_dir))
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    assert get_datasets_dir() == ds_dir.resolve()

    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="eval_stu_01",
        email="eval_stu_01@example.edu",
        password="StudentPass#001",
        role="student",
        student_id="EVAL_STU_01",
        db_path=db_file,
    )

    # Evidence retriever picks up the temporary DATASETS_DIR dynamically
    retriever = SubjectAwareEvidenceRetriever()
    ev_matches = retriever.retrieve("Mitochondria generate ATP in eukaryotic cells.", top_k=3, min_relevance=0.15)
    assert any(m.evidence["evidence_id"] == "EVD_EVAL_001" for m in ev_matches)

    client = TestClient(app)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "eval_stu_01", "password": "StudentPass#001"},
    )
    assert login_res.status_code == 200
    csrf = login_res.json()["csrf_token"]

    # Recommend across 65 items: CNT_065 (beyond index 50) must be rank 1 with no CLAIM_DATA_UNAVAILABLE penalty
    rec_res = client.post(
        "/api/v1/recommend",
        headers={"X-CSRF-Token": csrf},
        json={"student_id": "EVAL_STU_01", "top_k": 3},
    )
    assert rec_res.status_code == 200
    recs = rec_res.json()["recommendations"]
    assert len(recs) == 3
    assert recs[0]["content_id"] == "CNT_065"
    assert "CLAIM_DATA_UNAVAILABLE" not in recs[0]["reason"]
    assert recs[0]["score"] > 0.80


def test_sqlite_added_content_is_indexed_by_content_representation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "sqlite_tfidf.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)

    rep = ContentRepresentationService()
    assert rep.similarity("Quantum lattice cryptography primer", "CNT_SQLITE_999") == 0.0

    with db_session(db_file) as conn:
        conn.execute(
            """
            INSERT INTO learning_content (
                content_id, title, topic_id, content_type, difficulty,
                estimated_minutes, description, learning_objective,
                source_type, source_name, source_url, synthetic
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                "CNT_SQLITE_999",
                "Quantum Lattice Cryptography Primer",
                "TOPIC_001",
                "article",
                "intermediate",
                20,
                "Introduction to post-quantum lattice cryptography and ring learning with errors.",
                "Understand lattice hardness assumptions",
                "university_course",
                "Test Univ",
                "https://example.edu/qlc",
                1,
            ),
        )

    sim = rep.similarity("Quantum lattice cryptography primer", "CNT_SQLITE_999")
    assert sim > 0.30
    ranked = rep.rank_by_similarity("Quantum lattice cryptography", top_k=3)
    assert ranked[0][0] == "CNT_SQLITE_999"


def test_personalization_handles_missing_and_malformed_optional_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "malformed.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)

    with db_session(db_file) as conn:
        conn.execute(
            "UPDATE students SET time_available_minutes = ?, learning_preference = ?, programming_experience = ? WHERE student_id = ?;",
            ("", "", "novice_unknown", "STU_001"),
        )
        conn.execute(
            "UPDATE learning_content SET difficulty = ?, estimated_minutes = ? WHERE content_id = ?;",
            ("expert_tier", "", "CNT_001"),
        )

    p_service = PersonalizationService()
    res = p_service.get_recommendations(student_id="STU_001", top_k=5)
    assert len(res.recommendations) == 5
    item = p_service.evaluate_content_by_id("STU_001", "CNT_001")
    assert 0.0 <= item.personalization_score <= 1.0


def test_tutor_question_vs_answer_and_global_ps2_policy_separation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "tutor_policy.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="tutor_p0_stu",
        email="tutor_p0@example.edu",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        db_path=db_file,
    )

    client = TestClient(app)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "tutor_p0_stu", "password": "StudentPass#001"},
    )
    assert login_res.status_code == 200
    csrf = login_res.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    # a. General-knowledge question -> honest out-of-scope REVIEW, NEVER BLOCKED
    r_sun = client.post(
        "/api/v1/students/STU_001/tutor/messages",
        headers=headers,
        json={"message": "Which side does the Sun rise from?", "intent": "explanation"},
    )
    assert r_sun.status_code == 201
    sun_msg = r_sun.json()["tutor_message"]
    assert sun_msg["release_decision"] == "REVIEW"
    assert sun_msg["released"] is True
    assert "unavailable" in sun_msg["message_text"].lower()
    assert "BLOCKED" not in sun_msg["message_text"]

    # b. Unsupported non-CS question -> honest out-of-scope REVIEW, NEVER BLOCKED
    r_bio = client.post(
        "/api/v1/students/STU_001/tutor/messages",
        headers=headers,
        json={"message": "Explain photosynthesis in chloroplasts.", "intent": "explanation"},
    )
    assert r_bio.status_code == 201
    bio_msg = r_bio.json()["tutor_message"]
    assert bio_msg["release_decision"] == "REVIEW"
    assert bio_msg["released"] is True

    # c. Supported CS question -> RELEASE with verified evidence
    r_cs = client.post(
        "/api/v1/students/STU_001/tutor/messages",
        headers=headers,
        json={"message": "Explain how a stack operates in LIFO order.", "topic_id": "TOPIC_007", "intent": "explanation"},
    )
    assert r_cs.status_code == 201
    cs_msg = r_cs.json()["tutor_message"]
    assert cs_msg["release_decision"] == "RELEASE"
    assert cs_msg["released"] is True
    assert cs_msg["verification_request_id"] is not None

    # d. Contradicted factual answer -> BLOCKED (withheld)
    fake_contradicted = PreDeliveryVerifyResponseV1(
        reliability_score=12.0,
        hallucination_probability=0.85,
        confidence=0.9,
        factual_consistency=0.0,
        source_credibility=0.9,
        verdict="fabricated",
        flagged_spans=[],
        claim_details=[],
        claims_evaluated=1,
        issues=["Contradicted"],
        correction_recommendations=[],
        explanation="Contradicted",
        request_id="pdv_fake_contra",
        source_system="trustlearn_ai_tutor",
        content_key="tutor_STU_001_TOPIC_007",
        version=1,
        release_decision="BLOCK",
        released=False,
        regeneration_requested=True,
        policy_applied=PreDeliveryPolicyV1(),
        created_at="2026-12-19T00:00:00+00:00",
    )
    with patch("backend.services.tutor_service.run_pre_delivery_verification", return_value=fake_contradicted):
        r_contra = client.post(
            "/api/v1/students/STU_001/tutor/messages",
            headers=headers,
            json={"message": "Explain stacks", "topic_id": "TOPIC_007", "intent": "explanation"},
        )
    assert r_contra.status_code == 201
    contra_msg = r_contra.json()["tutor_message"]
    assert contra_msg["release_decision"] == "BLOCK"
    assert contra_msg["released"] is False

    # e. Global PS-2 pre-delivery endpoint still retains its own strict release policy (INSUFFICIENT_EVIDENCE < 50 -> BLOCK)
    r_global = client.post(
        "/api/v1/verify/pre-delivery",
        headers=headers,
        json={
            "source_system": "external_lms",
            "content_key": "global_policy_check",
            "response_text": "Zebras orbit Mars every Tuesday.",
        },
    )
    assert r_global.status_code == 200
    assert r_global.json()["release_decision"] == "BLOCK"


def test_seed_database_handles_blank_and_malformed_optional_csv_numerics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ds_dir = tmp_path / "messy_csvs"
    ds_dir.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "messy.db"

    _write_csv(
        ds_dir / "topics.csv",
        ["topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"],
        [
            {
                "topic_id": "T_001",
                "topic_name": "Algebra",
                "subject": "Math",
                "description": "Linear equations",
                "difficulty": "beginner",
                "prerequisite_topic_ids": "",
            }
        ],
    )
    _write_csv(
        ds_dir / "students.csv",
        [
            "student_id",
            "name",
            "course",
            "semester",
            "overall_score",
            "learning_preference",
            "time_available_minutes",
            "programming_experience",
            "synthetic",
        ],
        [
            {
                "student_id": "STU_BLANK",
                "name": "Blank Numerics",
                "course": "BSc",
                "semester": "",
                "overall_score": "   ",
                "learning_preference": "",
                "time_available_minutes": "not_a_number",
                "programming_experience": "",
                "synthetic": "true",
            },
            {
                "student_id": "STU_VALID",
                "name": "Valid Numerics",
                "course": "BSc",
                "semester": "3",
                "overall_score": "78.5",
                "learning_preference": "video",
                "time_available_minutes": "45",
                "programming_experience": "intermediate",
                "synthetic": "false",
            },
        ],
    )
    _write_csv(
        ds_dir / "learning_content.csv",
        [
            "content_id",
            "title",
            "topic_id",
            "content_type",
            "difficulty",
            "estimated_minutes",
            "description",
            "learning_objective",
            "source_type",
            "source_name",
            "source_url",
            "synthetic",
        ],
        [
            {
                "content_id": "CNT_BLANK",
                "title": "Blank Duration Lesson",
                "topic_id": "T_001",
                "content_type": "article",
                "difficulty": "",
                "estimated_minutes": "   ",
                "description": "Linear equations intro",
                "learning_objective": "",
                "source_type": "textbook",
                "source_name": "OpenMath",
                "source_url": "https://example.edu/math",
                "synthetic": "true",
            },
            {
                "content_id": "CNT_VALID",
                "title": "Valid Duration Lesson",
                "topic_id": "T_001",
                "content_type": "video",
                "difficulty": "beginner",
                "estimated_minutes": "25",
                "description": "Linear equations video",
                "learning_objective": "Solve equations",
                "source_type": "textbook",
                "source_name": "OpenMath",
                "source_url": "https://example.edu/math2",
                "synthetic": "false",
            },
        ],
    )
    _write_csv(
        ds_dir / "student_topic_performance.csv",
        [
            "student_id",
            "topic_id",
            "assessment_score",
            "mastery_level",
            "questions_attempted",
            "questions_correct",
        ],
        [
            {
                "student_id": "STU_BLANK",
                "topic_id": "T_001",
                "assessment_score": "invalid",
                "mastery_level": "weakness",
                "questions_attempted": "",
                "questions_correct": "N/A",
            },
            {
                "student_id": "STU_VALID",
                "topic_id": "T_001",
                "assessment_score": "82.25",
                "mastery_level": "mastery",
                "questions_attempted": "8",
                "questions_correct": "7",
            },
        ],
    )

    monkeypatch.setenv(DATASETS_DIR_ENV_VAR, str(ds_dir))
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))

    report = seed_database(db_path=db_file, strict=True)
    assert report.students_inserted == 2
    assert report.content_inserted == 2
    assert report.performance_inserted == 2

    with db_session(db_file) as conn:
        stu_blank = conn.execute("SELECT * FROM students WHERE student_id = 'STU_BLANK';").fetchone()
        stu_valid = conn.execute("SELECT * FROM students WHERE student_id = 'STU_VALID';").fetchone()
        cnt_blank = conn.execute("SELECT * FROM learning_content WHERE content_id = 'CNT_BLANK';").fetchone()
        cnt_valid = conn.execute("SELECT * FROM learning_content WHERE content_id = 'CNT_VALID';").fetchone()
        perf_blank = conn.execute(
            "SELECT * FROM student_topic_performance WHERE student_id = 'STU_BLANK';"
        ).fetchone()
        perf_valid = conn.execute(
            "SELECT * FROM student_topic_performance WHERE student_id = 'STU_VALID';"
        ).fetchone()

        assert stu_blank["semester"] == 1
        assert stu_blank["overall_score"] == 0.0
        assert stu_blank["time_available_minutes"] == 0
        assert stu_valid["semester"] == 3
        assert stu_valid["overall_score"] == 78.5
        assert stu_valid["time_available_minutes"] == 45

        assert cnt_blank["estimated_minutes"] == 0
        assert cnt_valid["estimated_minutes"] == 25

        assert perf_blank["assessment_score"] == 0.0
        assert perf_blank["questions_attempted"] == 0
        assert perf_blank["questions_correct"] == 0
        assert perf_valid["assessment_score"] == 82.25
        assert perf_valid["questions_attempted"] == 8
        assert perf_valid["questions_correct"] == 7

    # Recommendations also run cleanly on the seeded messy dataset
    p_res = PersonalizationService().get_recommendations(student_id="STU_BLANK", top_k=5)
    assert len(p_res.recommendations) == 2


def test_goal_history_persist_restart_and_duplicate_history_dedup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_file = tmp_path / "ps4_persist.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)

    from backend.db.repositories import (
        list_recommendation_history,
        list_student_goals,
        save_recommendation_history,
        upsert_student_goal,
    )

    upsert_student_goal("STU_001", "TOPIC_001", 85.0, db_path=db_file)
    first = save_recommendation_history(
        "STU_001",
        [{"content_id": "CNT_001", "title": "Arrays", "score": 0.9, "reason": "Test"}],
        top_k=1,
        context_topic_id="TOPIC_001",
        db_path=db_file,
    )
    second = save_recommendation_history(
        "STU_001",
        [{"content_id": "CNT_001", "title": "Arrays", "score": 0.9, "reason": "Test"}],
        top_k=1,
        context_topic_id="TOPIC_001",
        db_path=db_file,
    )
    assert first["recommendation_id"] == second["recommendation_id"]

    # Reinitialize the database object and verify persisted rows remain available.
    from backend.db.schema import init_db
    assert init_db(db_file) == 10
    assert len(list_student_goals("STU_001", db_path=db_file)) == 1
    total, history = list_recommendation_history("STU_001", db_path=db_file)
    assert total == 1
    assert history[0]["recommendation_id"] == first["recommendation_id"]


def test_external_alias_schema_goals_and_recommendation_history(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ds_dir = tmp_path / "aliased_datasets"
    ds_dir.mkdir()
    db_file = tmp_path / "aliased.db"

    _write_csv(
        ds_dir / "topic_mastery.csv",
        ["topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"],
        [{
            "topic_id": "ALG_001",
            "topic_name": "Algebra",
            "subject": "Mathematics",
            "description": "Foundational algebra",
            "difficulty": "easy",
            "prerequisite_topic_ids": "",
        }],
    )
    _write_csv(
        ds_dir / "student_profiles.csv",
        ["id", "student_name", "program", "term", "score", "learning_style", "duration_minutes", "experience"],
        [{
            "id": "EXT_STU_1",
            "student_name": "External Student",
            "program": "Mathematics",
            "term": "1",
            "score": "72",
            "learning_style": "visual",
            "duration_minutes": "30",
            "experience": "beginner",
        }],
    )
    _write_csv(
        ds_dir / "content_catalog.csv",
        ["item_id", "name", "topic", "format", "level", "duration", "summary", "objective", "source_type", "source_name", "source_url", "synthetic"],
        [{
            "item_id": "EXT_CNT_1",
            "name": "Algebra Foundations",
            "topic": "ALG_001",
            "format": "tutorial",
            "level": "beginner",
            "duration": "20",
            "summary": "Foundational algebra tutorial",
            "objective": "Solve linear equations",
            "source_type": "university_course",
            "source_name": "External University",
            "source_url": "https://example.edu/algebra",
            "synthetic": "false",
        }],
    )
    _write_csv(
        ds_dir / "assessment_scores.csv",
        ["user_id", "topic", "performance_score", "mastery", "attempted", "correct"],
        [{
            "user_id": "EXT_STU_1",
            "topic": "ALG_001",
            "performance_score": "55",
            "mastery": "",
            "attempted": "10",
            "correct": "5",
        }],
    )

    monkeypatch.setenv(DATASETS_DIR_ENV_VAR, str(ds_dir))
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))

    report = seed_database(db_path=db_file, strict=True)
    assert not report.has_errors
    assert report.students_inserted == 1
    assert report.content_inserted == 1
    assert report.performance_inserted == 1

    with db_session(db_file) as conn:
        student = conn.execute(
            "SELECT student_id, learning_preference, time_available_minutes FROM students WHERE student_id = 'EXT_STU_1';"
        ).fetchone()
        performance = conn.execute(
            "SELECT assessment_score, mastery_level FROM student_topic_performance WHERE student_id = 'EXT_STU_1';"
        ).fetchone()
    assert student["learning_preference"] == "visual"
    assert student["time_available_minutes"] == 30
    assert performance["assessment_score"] == 55.0
    assert performance["mastery_level"] == "weakness"

    create_user_account(
        username="ext_student",
        email="ext_student@example.edu",
        password="StudentPass#001",
        role="student",
        student_id="EXT_STU_1",
        db_path=db_file,
    )
    client = TestClient(app)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "ext_student", "password": "StudentPass#001"},
    )
    assert login_res.status_code == 200
    csrf = login_res.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    goal_res = client.put(
        "/api/v1/students/EXT_STU_1/goals",
        headers=headers,
        json={"topic_id": "ALG_001", "target_score": 85.0},
    )
    assert goal_res.status_code == 200
    assert goal_res.json()["goals"][0]["target_score"] == 85.0

    rec_res = client.post(
        "/api/v1/recommend",
        headers=headers,
        json={"student_id": "EXT_STU_1", "top_k": 1, "context": {"current_topic": "ALG_001"}},
    )
    assert rec_res.status_code == 200

    history_res = client.get(
        "/api/v1/students/EXT_STU_1/recommendation-history",
        headers=headers,
    )
    assert history_res.status_code == 200
    assert history_res.json()["total"] == 1
    assert history_res.json()["items"][0]["recommendations"][0]["content_id"] == "EXT_CNT_1"

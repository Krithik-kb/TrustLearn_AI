"""Automated regression tests for P3: Independent Evaluation & Generalisation Testing."""

import csv
from pathlib import Path
import pytest

from backend.db.config import DATASETS_DIR_ENV_VAR, DB_PATH_ENV_VAR
from backend.db.repositories import create_engagement_event, upsert_student_progress
from backend.db.seed import seed_database
from backend.services.curriculum_path_service import CurriculumPathService
from backend.services.personalization_service import PersonalizationService
from scripts.eval_p3_generalisation import run_p3_evaluation


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def test_prerequisite_cycle_and_invalid_dependency_detection() -> None:
    svc = CurriculumPathService()
    topics = {
        "T1": {"topic_id": "T1", "prerequisite_topic_ids": "T2", "difficulty": "easy"},
        "T2": {"topic_id": "T2", "prerequisite_topic_ids": "T1", "difficulty": "medium"},
        "T3": {"topic_id": "T3", "prerequisite_topic_ids": "NO_SUCH_TOPIC", "difficulty": "hard"},
    }
    res = svc.validate_prerequisite_graph(topics)
    assert res.is_valid_dag is False
    assert len(res.cycles) >= 1
    assert "T3 -> NO_SUCH_TOPIC (missing topic)" in res.invalid_dependencies


def test_empty_catalog_and_duplicate_csv_rows_handled_safely(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ds_dir = tmp_path / "edge_ds"
    ds_dir.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "edge.db"

    _write_csv(
        ds_dir / "topics.csv",
        ["topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"],
        [{"topic_id": "E_T1", "topic_name": "Logic", "subject": "Math", "description": "Propositional logic", "difficulty": "easy", "prerequisite_topic_ids": ""}],
    )
    # Duplicate student row in CSV -> idempotent upsert without crashing
    _write_csv(
        ds_dir / "students.csv",
        ["student_id", "name", "course", "semester", "overall_score", "learning_preference", "time_available_minutes", "programming_experience", "synthetic"],
        [
            {"student_id": "E_S1", "name": "First", "course": "Math", "semester": "1", "overall_score": "50", "learning_preference": "video", "time_available_minutes": "30", "programming_experience": "beginner", "synthetic": "true"},
            {"student_id": "E_S1", "name": "Duplicate Updated", "course": "Math", "semester": "1", "overall_score": "55", "learning_preference": "video", "time_available_minutes": "30", "programming_experience": "beginner", "synthetic": "true"},
        ],
    )
    _write_csv(
        ds_dir / "student_topic_performance.csv",
        ["student_id", "topic_id", "assessment_score", "mastery_level", "questions_attempted", "questions_correct"],
        [],
    )
    _write_csv(
        ds_dir / "learning_content.csv",
        ["content_id", "title", "topic_id", "content_type", "difficulty", "estimated_minutes", "description", "learning_objective", "source_type", "source_name", "source_url", "synthetic"],
        [],
    )

    monkeypatch.setenv(DATASETS_DIR_ENV_VAR, str(ds_dir))
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    report = seed_database(db_path=db_file, strict=True)
    assert report.students_inserted == 1
    assert report.students_updated == 1

    # Empty content catalogue returns empty recommendations cleanly (no crash)
    p_res = PersonalizationService().get_recommendations("E_S1", top_k=5)
    assert p_res.total_candidates_evaluated == 0
    assert p_res.recommendations == []


def test_goal_based_path_and_engagement_adaptation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ds_dir = tmp_path / "path_ds"
    ds_dir.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "path.db"

    _write_csv(
        ds_dir / "topics.csv",
        ["topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"],
        [
            {"topic_id": "G1", "topic_name": "Foundations", "subject": "CS", "description": "Basics", "difficulty": "easy", "prerequisite_topic_ids": ""},
            {"topic_id": "G2", "topic_name": "Intermediate", "subject": "CS", "description": "Mid", "difficulty": "medium", "prerequisite_topic_ids": "G1"},
            {"topic_id": "G3", "topic_name": "Unrelated", "subject": "CS", "description": "Other", "difficulty": "hard", "prerequisite_topic_ids": ""},
        ],
    )
    _write_csv(
        ds_dir / "students.csv",
        ["student_id", "name", "course", "semester", "overall_score", "learning_preference", "time_available_minutes", "programming_experience", "synthetic"],
        [{"student_id": "G_STU", "name": "Goal Learner", "course": "CS", "semester": "1", "overall_score": "45", "learning_preference": "visual", "time_available_minutes": "40", "programming_experience": "beginner", "synthetic": "true"}],
    )
    _write_csv(
        ds_dir / "student_topic_performance.csv",
        ["student_id", "topic_id", "assessment_score", "mastery_level", "questions_attempted", "questions_correct"],
        [{"student_id": "G_STU", "topic_id": "G1", "assessment_score": "40", "mastery_level": "weakness", "questions_attempted": "5", "questions_correct": "2"}],
    )
    _write_csv(
        ds_dir / "learning_content.csv",
        ["content_id", "title", "topic_id", "content_type", "difficulty", "estimated_minutes", "description", "learning_objective", "source_type", "source_name", "source_url", "synthetic"],
        [
            {"content_id": "GC_1V", "title": "Foundations Video", "topic_id": "G1", "content_type": "video", "difficulty": "beginner", "estimated_minutes": "15", "description": "Basics", "learning_objective": "Learn", "source_type": "university_course", "source_name": "Univ", "source_url": "https://example.edu/1", "synthetic": "true"},
            {"content_id": "GC_1P", "title": "Foundations Practice", "topic_id": "G1", "content_type": "practice", "difficulty": "beginner", "estimated_minutes": "15", "description": "Practice", "learning_objective": "Apply", "source_type": "university_course", "source_name": "Univ", "source_url": "https://example.edu/2", "synthetic": "true"},
            {"content_id": "GC_2", "title": "Intermediate Module", "topic_id": "G2", "content_type": "tutorial", "difficulty": "intermediate", "estimated_minutes": "20", "description": "Mid", "learning_objective": "Mid", "source_type": "university_course", "source_name": "Univ", "source_url": "https://example.edu/3", "synthetic": "true"},
        ],
    )

    monkeypatch.setenv(DATASETS_DIR_ENV_VAR, str(ds_dir))
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)

    path_svc = CurriculumPathService()
    goal_path = path_svc.generate_learning_path("G_STU", goal_topic_id="G2", db_path=db_file)
    assert goal_path.is_valid_dag is True
    assert [s.topic_id for s in goal_path.steps] == ["G1", "G2"]  # G3 excluded for goal G2
    assert goal_path.steps[0].recommended_content_id == "GC_1V"

    # Completing GC_1V shifts next G1 recommendation to GC_1P
    upsert_student_progress("G_STU", "GC_1V", "completed", 100.0, 15, db_path=db_file)
    create_engagement_event("G_STU", "content_completed", content_id="GC_1V", db_path=db_file)
    updated_path = path_svc.generate_learning_path("G_STU", goal_topic_id="G2", db_path=db_file)
    assert updated_path.steps[0].recommended_content_id == "GC_1P"


def test_p3_independent_evaluation_harness_executes_and_passes() -> None:
    report = run_p3_evaluation()
    ps2 = report["ps2_independent_evaluation"]
    ps4 = report["ps4_unseen_generalisation_evaluation"]
    compat = report["dataset_compatibility_checks"]

    assert ps2["total_cases"] == 72
    assert ps2["accuracy"] >= 0.70
    assert ps2["edge_case_suite"]["passed"] == ps2["edge_case_suite"]["total"]
    assert ps2["claim_correction_and_reverification_gap"]["implemented"] is False

    assert ps4["production_curriculum_dag_valid"] is True
    assert ps4["path_validity"] is True
    assert ps4["prerequisite_correctness"] is True
    assert ps4["reinforcement_and_acceleration_correct"] is True
    assert ps4["engagement_aware_improvement"] is True
    assert ps4["post_assessment_adaptation_correct"] is True

    assert compat["cycle_detection_works"] is True
    assert compat["invalid_dependency_detection_works"] is True

"""Automated regression tests for P3: Independent Evaluation & Generalisation Testing."""

import csv
import os
from datetime import datetime as real_datetime
from pathlib import Path
import pytest

from backend.db.config import DATASETS_DIR_ENV_VAR, DB_PATH_ENV_VAR
from backend.db.repositories import create_engagement_event, upsert_student_progress
from backend.db.seed import seed_database
from backend.services.curriculum_path_service import CurriculumPathService
from backend.services.personalization_service import PersonalizationService
import scripts.eval_p3_generalisation as p3_eval
from scripts.eval_p3_generalisation import run_p3_evaluation, save_p3_reports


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
    project_root = Path(__file__).resolve().parents[1]
    json_report = project_root / "reports" / "p3_evaluation.json"
    md_report = project_root / "reports" / "p3_evaluation.md"
    before_json = json_report.read_bytes() if json_report.exists() else None
    before_md = md_report.read_bytes() if md_report.exists() else None

    report = run_p3_evaluation()

    if before_json is None:
        assert not json_report.exists()
    if before_md is None:
        assert not md_report.exists()
    if before_json is not None:
        assert json_report.read_bytes() == before_json
    if before_md is not None:
        assert md_report.read_bytes() == before_md

    ps2 = report["ps2_independent_evaluation"]
    ps4 = report["ps4_unseen_generalisation_evaluation"]
    compat = report["dataset_compatibility_checks"]

    assert ps2["total_cases"] == 72
    assert ps2["challenge_fixture_claim_count"] == 72
    assert len(ps2["challenge_fixture_sha256"]) == 64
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


def test_p3_explicit_report_save_archives_existing_reports(tmp_path: Path) -> None:
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    json_report = reports_dir / "p3_evaluation.json"
    md_report = reports_dir / "p3_evaluation.md"
    json_report.write_text("old-json", encoding="utf-8")
    md_report.write_text("old-md", encoding="utf-8")

    report = run_p3_evaluation()
    json_path, md_path = save_p3_reports(report, reports_dir=reports_dir)

    assert Path(json_path).is_file()
    assert Path(md_path).is_file()
    history_files = list((reports_dir / "history").glob("p3_evaluation_*"))
    assert any(p.read_text(encoding="utf-8") == "old-json" for p in history_files)
    assert any(p.read_text(encoding="utf-8") == "old-md" for p in history_files)


def _fixed_p3_datetime(monkeypatch: pytest.MonkeyPatch) -> None:
    class FixedDatetime(real_datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is not None:
                return cls(2026, 1, 2, 3, 4, 5, tzinfo=tz)
            return cls(2026, 1, 2, 3, 4, 5)

    monkeypatch.setattr(p3_eval, "datetime", FixedDatetime)


def test_p3_archive_filename_collision_preserves_existing_archive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reports_dir = tmp_path / "reports"
    history_dir = reports_dir / "history"
    history_dir.mkdir(parents=True)
    json_report = reports_dir / "p3_evaluation.json"
    md_report = reports_dir / "p3_evaluation.md"
    json_report.write_text("old-json", encoding="utf-8")
    md_report.write_text("old-md", encoding="utf-8")

    base_json = history_dir / "p3_evaluation_20260102T030405Z.json"
    base_md = history_dir / "p3_evaluation_20260102T030405Z.md"
    base_json.write_text("existing-json-archive", encoding="utf-8")
    base_md.write_text("existing-md-archive", encoding="utf-8")
    _fixed_p3_datetime(monkeypatch)

    report = run_p3_evaluation()
    save_p3_reports(report, reports_dir=reports_dir)

    assert base_json.read_text(encoding="utf-8") == "existing-json-archive"
    assert base_md.read_text(encoding="utf-8") == "existing-md-archive"
    assert (history_dir / "p3_evaluation_20260102T030405Z_2.json").read_text(encoding="utf-8") == "old-json"
    assert (history_dir / "p3_evaluation_20260102T030405Z_2.md").read_text(encoding="utf-8") == "old-md"


def test_p3_failure_during_archival_preserves_live_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    json_report = reports_dir / "p3_evaluation.json"
    md_report = reports_dir / "p3_evaluation.md"
    json_report.write_text("old-json", encoding="utf-8")
    md_report.write_text("old-md", encoding="utf-8")

    real_open = os.open

    def fail_md_archive(path, *args, **kwargs):
        if str(path).endswith("p3_evaluation_20260102T030405Z.md"):
            raise OSError("injected markdown archive failure")
        return real_open(path, *args, **kwargs)

    _fixed_p3_datetime(monkeypatch)
    monkeypatch.setattr(p3_eval.os, "open", fail_md_archive)
    report = run_p3_evaluation()

    with pytest.raises(RuntimeError, match="P3 report archival failed"):
        save_p3_reports(report, reports_dir=reports_dir)

    assert json_report.read_text(encoding="utf-8") == "old-json"
    assert md_report.read_text(encoding="utf-8") == "old-md"
    history_dir = reports_dir / "history"
    if history_dir.exists():
        assert list(history_dir.iterdir()) == []


def test_p3_temporary_file_creation_failure_preserves_live_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    json_report = reports_dir / "p3_evaluation.json"
    md_report = reports_dir / "p3_evaluation.md"
    json_report.write_text("old-json", encoding="utf-8")
    md_report.write_text("old-md", encoding="utf-8")

    def fail_mkstemp(*args, **kwargs):
        raise OSError("injected temporary-file creation failure")

    monkeypatch.setattr(p3_eval.tempfile, "mkstemp", fail_mkstemp)
    report = run_p3_evaluation()

    with pytest.raises(RuntimeError, match="temporary-file creation or validation failed"):
        save_p3_reports(report, reports_dir=reports_dir)

    assert json_report.read_text(encoding="utf-8") == "old-json"
    assert md_report.read_text(encoding="utf-8") == "old-md"
    assert not list(reports_dir.glob(".*.tmp"))


def test_p3_temporary_file_write_failure_preserves_live_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    json_report = reports_dir / "p3_evaluation.json"
    md_report = reports_dir / "p3_evaluation.md"
    json_report.write_text("old-json", encoding="utf-8")
    md_report.write_text("old-md", encoding="utf-8")

    def fail_fdopen(*args, **kwargs):
        raise OSError("injected temporary-file write failure")

    monkeypatch.setattr(p3_eval.os, "fdopen", fail_fdopen)
    report = run_p3_evaluation()

    with pytest.raises(RuntimeError, match="temporary-file creation or validation failed"):
        save_p3_reports(report, reports_dir=reports_dir)

    assert json_report.read_text(encoding="utf-8") == "old-json"
    assert md_report.read_text(encoding="utf-8") == "old-md"
    assert not list(reports_dir.glob(".*.tmp"))


def test_p3_second_report_replacement_failure_restores_previous_pair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    json_report = reports_dir / "p3_evaluation.json"
    md_report = reports_dir / "p3_evaluation.md"
    json_report.write_text("old-json", encoding="utf-8")
    md_report.write_text("old-md", encoding="utf-8")

    real_replace = p3_eval.os.replace
    replacement_count = {"count": 0}

    def fail_second_replacement(source, destination):
        replacement_count["count"] += 1
        if replacement_count["count"] == 2:
            raise OSError("injected second report replacement failure")
        return real_replace(source, destination)

    monkeypatch.setattr(p3_eval.os, "replace", fail_second_replacement)
    report = run_p3_evaluation()

    with pytest.raises(RuntimeError, match="previous report pair was restored"):
        save_p3_reports(report, reports_dir=reports_dir)

    assert json_report.read_text(encoding="utf-8") == "old-json"
    assert md_report.read_text(encoding="utf-8") == "old-md"
    assert not list(reports_dir.glob(".*.tmp"))


def test_p3_unsuccessful_restoration_is_reported_clearly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    json_report = reports_dir / "p3_evaluation.json"
    md_report = reports_dir / "p3_evaluation.md"
    json_report.write_text("old-json", encoding="utf-8")
    md_report.write_text("old-md", encoding="utf-8")

    real_replace = p3_eval.os.replace
    replacement_count = {"count": 0}

    def fail_replacement_and_json_restore(source, destination):
        replacement_count["count"] += 1
        if replacement_count["count"] in {2, 3}:
            raise OSError("injected replacement or restoration failure")
        return real_replace(source, destination)

    monkeypatch.setattr(p3_eval.os, "replace", fail_replacement_and_json_restore)
    report = run_p3_evaluation()

    with pytest.raises(RuntimeError, match="restoration was unsuccessful"):
        save_p3_reports(report, reports_dir=reports_dir)

    assert not list(reports_dir.glob(".*.tmp"))

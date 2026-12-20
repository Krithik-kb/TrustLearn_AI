"""Dataset loading utilities for backend services."""

import csv
import os
from typing import Dict, List, Optional

from backend.db.config import get_datasets_dir as _resolve_datasets_dir

DATASETS_DIR = str(_resolve_datasets_dir())


def get_datasets_dir() -> str:
    """Return the active datasets directory, honoring runtime DATASETS_DIR overrides."""
    return str(_resolve_datasets_dir())


def load_csv_data(filename: str, fallback_filenames: Optional[List[str]] = None) -> List[Dict[str, str]]:
    """Helper to read CSV dataset file from active DATASETS_DIR with fallback support."""
    active_dir = get_datasets_dir()
    candidate_names = [filename] + (fallback_filenames or [])
    for name in candidate_names:
        filepath = os.path.normpath(os.path.join(active_dir, name))
        if os.path.exists(filepath):
            with open(filepath, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                return list(reader)
    raise FileNotFoundError(f"None of the candidate dataset files found: {candidate_names} in {active_dir}")


def _normalize_row_keys(rows: List[Dict[str, str]], key_mappings: Dict[str, str]) -> List[Dict[str, str]]:
    """Normalize row keys based on alias mappings while preserving existing fields."""
    normalized = []
    for r in rows:
        item = dict(r)
        for standard_key, alias_key in key_mappings.items():
            if standard_key not in item and alias_key in item:
                item[standard_key] = item[alias_key]
        normalized.append(item)
    return normalized


def get_all_students() -> Dict[str, Dict[str, str]]:
    """Load all student records keyed by student_id."""
    rows = load_csv_data("students.csv", fallback_filenames=["student_profiles.csv"])
    normalized = _normalize_row_keys(rows, {"student_id": "id", "name": "student_name"})
    return {r["student_id"]: r for r in normalized}


def get_student_by_id(student_id: str) -> Optional[Dict[str, str]]:
    """Retrieve a single student record by student_id."""
    students = get_all_students()
    return students.get(student_id)


def get_all_topics() -> Dict[str, Dict[str, str]]:
    """Load all topic records keyed by topic_id."""
    rows = load_csv_data("topics.csv", fallback_filenames=["topic_mastery.csv", "curriculum_topics.csv"])
    normalized = _normalize_row_keys(rows, {"topic_id": "id", "topic_name": "name"})
    return {r["topic_id"]: r for r in normalized}


def get_student_performance(student_id: str) -> List[Dict[str, str]]:
    """Retrieve all topic performance records for a specific student_id."""
    rows = load_csv_data(
        "student_topic_performance.csv",
        fallback_filenames=["assessment_scores.csv", "topic_mastery.csv"]
    )
    normalized = _normalize_row_keys(
        rows,
        {
            "student_id": "user_id",
            "topic_id": "topic",
            "assessment_score": "score",
            "mastery_level": "mastery"
        }
    )
    return [r for r in normalized if r["student_id"] == student_id]


def get_all_learning_content() -> List[Dict[str, str]]:
    """Retrieve all learning content records (supports learning_content.csv and content_catalog.csv)."""
    rows = load_csv_data("learning_content.csv", fallback_filenames=["content_catalog.csv"])
    return _normalize_row_keys(
        rows,
        {
            "content_id": "item_id",
            "topic_id": "topic",
            "estimated_minutes": "duration_minutes",
            "content_type": "format"
        }
    )


def get_all_engagement_logs() -> List[Dict[str, str]]:
    """Retrieve all logged user interaction and completion records if present."""
    try:
        rows = load_csv_data("engagement_logs.csv", fallback_filenames=["interactions.csv", "user_logs.csv"])
        return _normalize_row_keys(
            rows,
            {
                "student_id": "user_id",
                "content_id": "item_id",
                "completed": "completion_status"
            }
        )
    except FileNotFoundError:
        return []


def get_all_relevance_labels() -> List[Dict[str, str]]:
    """Load optional independent relevance judgments if an evaluator supplied them.

    Supports canonical and common external names. This function is intentionally
    separate from the development weakness-derived labels in scripts/eval_ps4.py.
    """
    try:
        rows = load_csv_data(
            "independent_relevance_labels.csv",
            fallback_filenames=["relevance_labels.csv", "held_out_relevance.csv"],
        )
    except FileNotFoundError:
        return []
    return _normalize_row_keys(
        rows,
        {
            "student_id": "user_id",
            "content_id": "item_id",
            "topic_id": "topic",
            "relevance": "label",
        },
    )


def get_all_evidence() -> List[Dict[str, str]]:
    """Retrieve all ground-truth evidence records from evidence.csv."""
    rows = load_csv_data("evidence.csv", fallback_filenames=["reference_evidence.csv"])
    return _normalize_row_keys(rows, {"evidence_id": "id", "topic_id": "topic"})



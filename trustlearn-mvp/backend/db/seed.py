"""Idempotent CSV seeding and relationship integrity verification for TrustLearn SQLite DB."""

import csv
from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Dict, List, Optional, Set, Tuple, Union

from backend.db.config import get_datasets_dir
from backend.db.connection import db_session
from backend.db.schema import init_db


@dataclass
class SeedReport:
    """Summary of an idempotent database seeding run."""

    topics_inserted: int = 0
    topics_updated: int = 0
    students_inserted: int = 0
    students_updated: int = 0
    content_inserted: int = 0
    content_updated: int = 0
    performance_inserted: int = 0
    performance_updated: int = 0
    questions_inserted: int = 0
    questions_updated: int = 0
    invalid_relationships: List[str] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        """Return True if any missing or invalid relationships were detected."""
        return len(self.invalid_relationships) > 0


def _parse_bool_int(raw: Optional[str], default: int = 0) -> int:
    if raw is None or raw.strip() == "":
        return default
    return 1 if raw.strip().lower() in {"true", "1", "yes"} else 0


def _parse_int(
    raw: Optional[str],
    default: int,
    minimum: int = 0,
) -> int:
    """Safely parse optional CSV integer fields (None, blank, whitespace, malformed) within schema bounds."""
    if raw is None:
        return default
    cleaned = str(raw).strip()
    if not cleaned:
        return default
    try:
        val = int(float(cleaned))
        return val if val >= minimum else default
    except (ValueError, TypeError):
        return default


def _parse_float(
    raw: Optional[str],
    default: float,
    minimum: float = 0.0,
    maximum: float = 100.0,
) -> float:
    """Safely parse optional CSV float fields (None, blank, whitespace, malformed) within schema bounds."""
    if raw is None:
        return default
    cleaned = str(raw).strip()
    if not cleaned:
        return default
    try:
        val = float(cleaned)
        if val != val:  # NaN check
            return default
        if val < minimum or val > maximum:
            return default
        return val
    except (ValueError, TypeError):
        return default


def _read_csv_rows(csv_path: Path) -> List[Dict[str, str]]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Required production CSV dataset not found: {csv_path}")
    with csv_path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _find_csv_file(base_dir: Path, canonical_name: str, fallback_names: List[str]) -> Path:
    for name in [canonical_name, *fallback_names]:
        candidate = base_dir / name
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        f"Required production CSV dataset not found: {base_dir / canonical_name}"
    )


def _normalize_aliases(
    row: Dict[str, str],
    aliases: Dict[str, List[str]],
) -> Dict[str, str]:
    """Fill canonical PS-4 field names from documented external column aliases."""
    normalized = dict(row)
    for canonical, alternatives in aliases.items():
        if canonical in normalized:
            continue
        for alias in alternatives:
            if alias in normalized:
                normalized[canonical] = normalized.get(alias) or ""
                break
    return normalized


def seed_database(
    db_path: Optional[Union[str, Path]] = None,
    datasets_dir: Optional[Union[str, Path]] = None,
    strict: bool = False,
) -> SeedReport:
    """Seed SQLite tables idempotently from production CSV datasets only.

    Never seeds verification_benchmark.csv or verification_benchmark_v2.csv.
    Reports missing or invalid foreign-key relationships in SeedReport.
    """
    init_db(db_path)
    base_dir = get_datasets_dir(datasets_dir)

    topic_rows = [
        _normalize_aliases(r, {
            "topic_id": ["id", "topic"],
            "topic_name": ["name", "title"],
            "subject": ["category", "domain"],
            "description": ["summary"],
            "difficulty": ["level"],
            "prerequisite_topic_ids": ["prerequisites", "prerequisite_ids"],
        })
        for r in _read_csv_rows(_find_csv_file(base_dir, "topics.csv", ["topic_mastery.csv", "curriculum_topics.csv"]))
    ]
    student_rows = [
        _normalize_aliases(r, {
            "student_id": ["id", "user_id"],
            "name": ["student_name", "full_name"],
            "course": ["program", "course_name"],
            "semester": ["term"],
            "overall_score": ["score", "overall_performance"],
            "learning_preference": ["preferred_format", "learning_style", "preference"],
            "time_available_minutes": ["time_available", "duration_minutes", "study_time_minutes"],
            "programming_experience": ["experience_level", "experience"],
        })
        for r in _read_csv_rows(_find_csv_file(base_dir, "students.csv", ["student_profiles.csv"]))
    ]
    content_rows = [
        _normalize_aliases(r, {
            "content_id": ["id", "item_id"],
            "title": ["name", "resource_title"],
            "topic_id": ["topic"],
            "content_type": ["format", "resource_type"],
            "difficulty": ["level", "difficulty_level"],
            "estimated_minutes": ["duration_minutes", "duration", "minutes"],
            "description": ["summary"],
            "learning_objective": ["objective", "goal"],
        })
        for r in _read_csv_rows(_find_csv_file(base_dir, "learning_content.csv", ["content_catalog.csv"]))
    ]
    perf_rows = [
        _normalize_aliases(r, {
            "student_id": ["id", "user_id"],
            "topic_id": ["topic"],
            "assessment_score": ["score", "quiz_score", "assignment_score", "performance_score"],
            "mastery_level": ["mastery", "status"],
            "questions_attempted": ["attempted", "num_attempted"],
            "questions_correct": ["correct", "num_correct"],
        })
        for r in _read_csv_rows(_find_csv_file(
            base_dir,
            "student_topic_performance.csv",
            ["assessment_scores.csv", "topic_mastery.csv"],
        ))
    ]
    questions_csv = base_dir / "questions.csv"
    question_rows = _read_csv_rows(questions_csv) if questions_csv.exists() else []

    report = SeedReport()
    known_topic_ids: Set[str] = {r["topic_id"].strip() for r in topic_rows if r.get("topic_id")}
    known_student_ids: Set[str] = {r["student_id"].strip() for r in student_rows if r.get("student_id")}

    for label, rows, id_field in (
        ("topics.csv", topic_rows, "topic_id"),
        ("students.csv", student_rows, "student_id"),
        ("learning_content.csv", content_rows, "content_id"),
    ):
        seen: Set[str] = set()
        for row in rows:
            raw_id = str(row.get(id_field) or "").strip()
            if not raw_id:
                report.invalid_relationships.append(f"{label}: row is missing required '{id_field}'")
            elif raw_id in seen:
                if not strict:
                    report.invalid_relationships.append(f"{label}: duplicate '{id_field}' '{raw_id}'")
            else:
                seen.add(raw_id)

    for r in topic_rows:
        prereq_raw = (r.get("prerequisite_topic_ids") or "").strip()
        if prereq_raw:
            for prereq_id in [p.strip() for p in re.split(r"[|,]", prereq_raw) if p.strip()]:
                if prereq_id not in known_topic_ids:
                    report.invalid_relationships.append(
                        f"topics.csv:{r.get('topic_id')} references unknown prerequisite_topic_id '{prereq_id}'"
                    )

    adj: Dict[str, List[str]] = {tid: [] for tid in known_topic_ids}
    indegree: Dict[str, int] = {tid: 0 for tid in known_topic_ids}
    for r in topic_rows:
        tid = str(r.get("topic_id") or "").strip()
        for pid in [p.strip() for p in re.split(r"[|,]", str(r.get("prerequisite_topic_ids") or "")) if p.strip()]:
            if pid in known_topic_ids:
                adj[pid].append(tid)
                indegree[tid] = indegree.get(tid, 0) + 1
    queue = [tid for tid, degree in indegree.items() if degree == 0]
    visited_count = 0
    while queue:
        current = queue.pop(0)
        visited_count += 1
        for child in adj.get(current, []):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if visited_count != len(known_topic_ids):
        cyclic_topics = sorted(tid for tid, degree in indegree.items() if degree > 0)
        report.invalid_relationships.append(
            "topics.csv: prerequisite cycle detected involving "
            + ", ".join(cyclic_topics)
        )

    with db_session(db_path) as conn:
        existing_topics = {
            row["topic_id"] for row in conn.execute("SELECT topic_id FROM topics;").fetchall()
        }
        for r in topic_rows:
            t_id = r["topic_id"].strip()
            conn.execute(
                """
                INSERT INTO topics (topic_id, topic_name, subject, description, difficulty, prerequisite_topic_ids)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(topic_id) DO UPDATE SET
                    topic_name = excluded.topic_name,
                    subject = excluded.subject,
                    description = excluded.description,
                    difficulty = excluded.difficulty,
                    prerequisite_topic_ids = excluded.prerequisite_topic_ids;
                """,
                (
                    t_id,
                    r["topic_name"].strip(),
                    r["subject"].strip(),
                    r["description"].strip(),
                    r["difficulty"].strip(),
                    (r.get("prerequisite_topic_ids") or "").strip(),
                ),
            )
            if t_id in existing_topics:
                report.topics_updated += 1
            else:
                report.topics_inserted += 1
                existing_topics.add(t_id)

        existing_students = {
            row["student_id"] for row in conn.execute("SELECT student_id FROM students;").fetchall()
        }
        for r in student_rows:
            s_id = r["student_id"].strip()
            conn.execute(
                """
                INSERT INTO students (
                    student_id, name, course, semester, overall_score,
                    learning_preference, time_available_minutes, programming_experience, synthetic
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id) DO UPDATE SET
                    name = excluded.name,
                    course = excluded.course,
                    semester = excluded.semester,
                    overall_score = excluded.overall_score,
                    learning_preference = excluded.learning_preference,
                    time_available_minutes = excluded.time_available_minutes,
                    programming_experience = excluded.programming_experience,
                    synthetic = excluded.synthetic;
                """,
                (
                    s_id,
                    r["name"].strip(),
                    (r.get("course") or "").strip(),
                    _parse_int(r.get("semester"), default=1, minimum=1),
                    _parse_float(r.get("overall_score"), default=0.0, minimum=0.0, maximum=100.0),
                    (r.get("learning_preference") or "").strip(),
                    _parse_int(r.get("time_available_minutes"), default=0, minimum=0),
                    (r.get("programming_experience") or "").strip(),
                    _parse_bool_int(r.get("synthetic"), default=1),
                ),
            )
            if s_id in existing_students:
                report.students_updated += 1
            else:
                report.students_inserted += 1
                existing_students.add(s_id)

        existing_content = {
            row["content_id"] for row in conn.execute("SELECT content_id FROM learning_content;").fetchall()
        }
        for r in content_rows:
            c_id = r["content_id"].strip()
            t_id = r["topic_id"].strip()
            if t_id not in existing_topics:
                report.invalid_relationships.append(
                    f"learning_content.csv:{c_id} references missing topic_id '{t_id}'"
                )
                continue
            conn.execute(
                """
                INSERT INTO learning_content (
                    content_id, title, topic_id, content_type, difficulty,
                    estimated_minutes, description, learning_objective,
                    source_type, source_name, source_url, synthetic
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(content_id) DO UPDATE SET
                    title = excluded.title,
                    topic_id = excluded.topic_id,
                    content_type = excluded.content_type,
                    difficulty = excluded.difficulty,
                    estimated_minutes = excluded.estimated_minutes,
                    description = excluded.description,
                    learning_objective = excluded.learning_objective,
                    source_type = excluded.source_type,
                    source_name = excluded.source_name,
                    source_url = excluded.source_url,
                    synthetic = excluded.synthetic;
                """,
                (
                    c_id,
                    r["title"].strip(),
                    t_id,
                    (r.get("content_type") or "article").strip() or "article",
                    (r.get("difficulty") or "").strip(),
                    _parse_int(r.get("estimated_minutes"), default=0, minimum=0),
                    (r.get("description") or "").strip(),
                    (r.get("learning_objective") or "").strip(),
                    (r.get("source_type") or "").strip(),
                    (r.get("source_name") or "").strip(),
                    (r.get("source_url") or "").strip(),
                    _parse_bool_int(r.get("synthetic"), default=0),
                ),
            )
            if c_id in existing_content:
                report.content_updated += 1
            else:
                report.content_inserted += 1
                existing_content.add(c_id)

        existing_perf: Set[Tuple[str, str]] = {
            (row["student_id"], row["topic_id"])
            for row in conn.execute("SELECT student_id, topic_id FROM student_topic_performance;").fetchall()
        }
        seen_perf: Set[Tuple[str, str]] = set()
        for r in perf_rows:
            s_id = r["student_id"].strip()
            t_id = r["topic_id"].strip()
            perf_key = (s_id, t_id)
            if perf_key in seen_perf:
                if not strict:
                    report.invalid_relationships.append(
                        f"student_topic_performance.csv: duplicate student/topic pair ({s_id}, {t_id})"
                    )
                continue
            seen_perf.add(perf_key)
            missing_parts: List[str] = []
            if s_id not in existing_students:
                missing_parts.append(f"student_id '{s_id}'")
            if t_id not in existing_topics:
                missing_parts.append(f"topic_id '{t_id}'")
            if missing_parts:
                report.invalid_relationships.append(
                    f"student_topic_performance.csv:({s_id}, {t_id}) references missing {', '.join(missing_parts)}"
                )
                continue

            score = _parse_float(r.get("assessment_score"), default=0.0, minimum=0.0, maximum=100.0)
            raw_level = (r.get("mastery_level") or "").strip().lower()
            if raw_level not in {"weakness", "developing", "mastery"}:
                if score >= 80.0:
                    raw_level = "mastery"
                elif score >= 60.0:
                    raw_level = "developing"
                else:
                    raw_level = "weakness"

            conn.execute(
                """
                INSERT INTO student_topic_performance (
                    student_id, topic_id, assessment_score, mastery_level,
                    questions_attempted, questions_correct
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id, topic_id) DO UPDATE SET
                    assessment_score = excluded.assessment_score,
                    mastery_level = excluded.mastery_level,
                    questions_attempted = excluded.questions_attempted,
                    questions_correct = excluded.questions_correct;
                """,
                (
                    s_id,
                    t_id,
                    score,
                    raw_level,
                    _parse_int(r.get("questions_attempted"), default=0, minimum=0),
                    _parse_int(r.get("questions_correct"), default=0, minimum=0),
                ),
            )
            key = (s_id, t_id)
            if key in existing_perf:
                report.performance_updated += 1
            else:
                report.performance_inserted += 1
                existing_perf.add(key)

        if question_rows:
            existing_questions = {
                row["question_id"] for row in conn.execute("SELECT question_id FROM questions;").fetchall()
            }
            for r in question_rows:
                q_id = r["question_id"].strip()
                t_id = r["topic_id"].strip()
                if t_id not in existing_topics:
                    report.invalid_relationships.append(
                        f"questions.csv:{q_id} references missing topic_id '{t_id}'"
                    )
                    continue
                correct_opt = r["correct_option"].strip().upper()
                if correct_opt not in {"A", "B", "C", "D"}:
                    report.invalid_relationships.append(
                        f"questions.csv:{q_id} has invalid correct_option '{correct_opt}'"
                    )
                    continue
                conn.execute(
                    """
                    INSERT INTO questions (
                        question_id, topic_id, question_text,
                        option_a, option_b, option_c, option_d,
                        correct_option, explanation, difficulty, synthetic, source_note
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(question_id) DO UPDATE SET
                        topic_id = excluded.topic_id,
                        question_text = excluded.question_text,
                        option_a = excluded.option_a,
                        option_b = excluded.option_b,
                        option_c = excluded.option_c,
                        option_d = excluded.option_d,
                        correct_option = excluded.correct_option,
                        explanation = excluded.explanation,
                        difficulty = excluded.difficulty,
                        synthetic = excluded.synthetic,
                        source_note = excluded.source_note;
                    """,
                    (
                        q_id,
                        t_id,
                        r["question_text"].strip(),
                        r["option_a"].strip(),
                        r["option_b"].strip(),
                        r["option_c"].strip(),
                        r["option_d"].strip(),
                        correct_opt,
                        r["explanation"].strip(),
                        (r.get("difficulty") or "medium").strip(),
                        _parse_bool_int(r.get("synthetic"), default=0),
                        (r.get("source_note") or "").strip(),
                    ),
                )
                if q_id in existing_questions:
                    report.questions_updated += 1
                else:
                    report.questions_inserted += 1
                    existing_questions.add(q_id)

        if strict and report.invalid_relationships:
            raise ValueError(
                "Invalid dataset relationships detected during seeding: "
                + "; ".join(report.invalid_relationships)
            )

    return report


def ensure_database_seeded(
    db_path: Optional[Union[str, Path]] = None,
    datasets_dir: Optional[Union[str, Path]] = None,
) -> Optional[SeedReport]:
    """Initialize schema and seed production data if core tables are empty."""
    init_db(db_path)
    with db_session(db_path) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) AS cnt FROM {table};").fetchone()["cnt"]
            for table in ("topics", "students", "learning_content", "student_topic_performance", "questions")
        }
    if any(count == 0 for count in counts.values()):
        return seed_database(db_path=db_path, datasets_dir=datasets_dir, strict=False)
    return None

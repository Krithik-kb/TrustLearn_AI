"""SQLite repository queries for students, topics, learning content, and performance."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional, Tuple, Union

from backend.db.connection import db_session
from backend.db.config import get_revision_retention_days


class StudentNotFoundDBError(Exception):
    """Raised when a referenced student_id does not exist in SQLite."""


class ContentNotFoundDBError(Exception):
    """Raised when a referenced content_id does not exist in SQLite."""


class ProgressNotFoundDBError(Exception):
    """Raised when a progress record does not exist for partial update."""


class TopicNotFoundDBError(Exception):
    """Raised when a referenced topic_id does not exist in SQLite."""


def _safe_int(val: Any, default: int) -> int:
    """Safely convert optional SQLite numeric fields (handles None, '', malformed strings)."""
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return int(val)
    text = str(val).strip()
    if not text:
        return default
    try:
        return int(float(text))
    except (ValueError, TypeError):
        return default


def classify_mastery_level(score: float) -> str:
    """Deterministically classify a 0-100 mastery score into weakness, developing, or mastery."""
    if score >= 80.0:
        return "mastery"
    if score >= 60.0:
        return "developing"
    return "weakness"


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _ensure_student_exists(conn: sqlite3.Connection, student_id: str) -> str:
    sid = student_id.strip()
    row = conn.execute("SELECT 1 FROM students WHERE student_id = ?;", (sid,)).fetchone()
    if not row:
        raise StudentNotFoundDBError(f"Student '{sid}' not found.")
    return sid


def _get_content_topic_id(conn: sqlite3.Connection, content_id: str) -> Tuple[str, str]:
    cid = content_id.strip()
    row = conn.execute(
        "SELECT content_id, topic_id FROM learning_content WHERE content_id = ?;",
        (cid,),
    ).fetchone()
    if not row:
        raise ContentNotFoundDBError(f"Learning content '{cid}' not found.")
    return str(row["content_id"]), str(row["topic_id"])


def _row_to_progress_dict(r: sqlite3.Row) -> Dict[str, Any]:
    return {
        "progress_id": int(r["progress_id"]),
        "student_id": r["student_id"],
        "content_id": r["content_id"],
        "content_title": r["content_title"],
        "topic_id": r["topic_id"],
        "topic_name": r["topic_name"],
        "status": r["status"],
        "progress_percent": float(r["progress_percent"]),
        "time_spent_minutes": int(r["time_spent_minutes"]),
        "last_accessed_at": r["last_accessed_at"],
        "updated_at": r["updated_at"],
        "completed_at": r["completed_at"],
    }


def _row_to_event_dict(r: sqlite3.Row) -> Dict[str, Any]:
    raw_meta = r["metadata_json"] or "{}"
    try:
        metadata = json.loads(raw_meta)
        if not isinstance(metadata, dict):
            metadata = {}
    except json.JSONDecodeError:
        metadata = {}
    return {
        "event_id": int(r["event_id"]),
        "student_id": r["student_id"],
        "content_id": r["content_id"],
        "topic_id": r["topic_id"],
        "event_type": r["event_type"],
        "duration_seconds": int(r["duration_seconds"]),
        "metadata": metadata,
        "created_at": r["created_at"],
    }


def upsert_student_goal(
    student_id: str,
    topic_id: str,
    target_score: float,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create or reactivate a student's persisted topic learning goal."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        tid = topic_id.strip()
        topic = conn.execute(
            "SELECT topic_id, topic_name FROM topics WHERE topic_id = ?;",
            (tid,),
        ).fetchone()
        if not topic:
            raise TopicNotFoundDBError(f"Topic '{tid}' not found.")
        now_iso = _utc_now_iso()
        conn.execute(
            """
            INSERT INTO student_goals (
                student_id, topic_id, target_score, status, created_at, updated_at
            )
            VALUES (?, ?, ?, 'active', ?, ?)
            ON CONFLICT(student_id, topic_id) DO UPDATE SET
                target_score = excluded.target_score,
                status = 'active',
                updated_at = excluded.updated_at;
            """,
            (sid, tid, float(target_score), now_iso, now_iso),
        )
        row = conn.execute(
            """
            SELECT goal_id, student_id, topic_id, target_score, status, created_at, updated_at
            FROM student_goals
            WHERE student_id = ? AND topic_id = ?;
            """,
            (sid, tid),
        ).fetchone()
    return {
        "goal_id": int(row["goal_id"]),
        "student_id": row["student_id"],
        "topic_id": row["topic_id"],
        "topic_name": topic["topic_name"],
        "target_score": float(row["target_score"]),
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_student_goals(
    student_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """Return persisted learning goals for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        rows = conn.execute(
            """
            SELECT g.goal_id, g.student_id, g.topic_id, t.topic_name,
                   g.target_score, g.status, g.created_at, g.updated_at
            FROM student_goals g
            JOIN topics t ON t.topic_id = g.topic_id
            WHERE g.student_id = ?
            ORDER BY g.updated_at DESC, g.goal_id DESC;
            """,
            (sid,),
        ).fetchall()
    return [
        {
            "goal_id": int(row["goal_id"]),
            "student_id": row["student_id"],
            "topic_id": row["topic_id"],
            "topic_name": row["topic_name"],
            "target_score": float(row["target_score"]),
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        for row in rows
    ]


def save_recommendation_history(
    student_id: str,
    recommendations: List[Dict[str, Any]],
    top_k: int,
    context_topic_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist the generated recommendation set for later audit and history inspection."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        generated_at = _utc_now_iso()
        context = context_topic_id.strip() if context_topic_id else None
        if context:
            exists = conn.execute(
                "SELECT 1 FROM topics WHERE topic_id = ?;",
                (context,),
            ).fetchone()
            if not exists:
                context = None
        payload_json = json.dumps(recommendations, ensure_ascii=False)
        latest = conn.execute(
            """
            SELECT recommendation_id, student_id, generated_at,
                   context_topic_id, top_k, payload_json
            FROM recommendation_history
            WHERE student_id = ?
            ORDER BY recommendation_id DESC
            LIMIT 1;
            """,
            (sid,),
        ).fetchone()
        if (
            latest
            and latest["context_topic_id"] == context
            and int(latest["top_k"]) == int(top_k)
            and latest["payload_json"] == payload_json
        ):
            return {
                "recommendation_id": int(latest["recommendation_id"]),
                "student_id": latest["student_id"],
                "generated_at": latest["generated_at"],
                "context_topic_id": latest["context_topic_id"],
                "top_k": int(latest["top_k"]),
                "recommendations": recommendations,
            }
        conn.execute(
            """
            INSERT INTO recommendation_history (
                student_id, generated_at, context_topic_id, top_k, payload_json
            )
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                sid,
                generated_at,
                context,
                int(top_k),
                payload_json,
            ),
        )
        row = conn.execute(
            """
            SELECT recommendation_id, student_id, generated_at,
                   context_topic_id, top_k, payload_json
            FROM recommendation_history
            WHERE student_id = ?
            ORDER BY recommendation_id DESC
            LIMIT 1;
            """,
            (sid,),
        ).fetchone()
    return {
        "recommendation_id": int(row["recommendation_id"]),
        "student_id": row["student_id"],
        "generated_at": row["generated_at"],
        "context_topic_id": row["context_topic_id"],
        "top_k": int(row["top_k"]),
        "recommendations": json.loads(row["payload_json"]),
    }


def list_recommendation_history(
    student_id: str,
    limit: int = 20,
    offset: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return paginated recommendation history for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        total = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM recommendation_history WHERE student_id = ?;",
                (sid,),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            """
            SELECT recommendation_id, student_id, generated_at,
                   context_topic_id, top_k, payload_json
            FROM recommendation_history
            WHERE student_id = ?
            ORDER BY recommendation_id DESC
            LIMIT ? OFFSET ?;
            """,
            (sid, limit, offset),
        ).fetchall()
    history: List[Dict[str, Any]] = []
    for row in rows:
        try:
            payload = json.loads(row["payload_json"])
            if not isinstance(payload, list):
                payload = []
        except json.JSONDecodeError:
            payload = []
        history.append({
            "recommendation_id": int(row["recommendation_id"]),
            "student_id": row["student_id"],
            "generated_at": row["generated_at"],
            "context_topic_id": row["context_topic_id"],
            "top_k": int(row["top_k"]),
            "recommendations": payload,
        })
    return total, history


def list_students(
    db_path: Optional[Union[str, Path]] = None,
    limit: int = 50,
    offset: int = 0,
    course: Optional[str] = None,
    programming_experience: Optional[str] = None,
    learning_preference: Optional[str] = None,
    search: Optional[str] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total matching count and paginated student records."""
    clauses: List[str] = []
    params: List[Any] = []

    if course and course.strip():
        clauses.append("LOWER(course) = LOWER(?)")
        params.append(course.strip())
    if programming_experience and programming_experience.strip():
        clauses.append("LOWER(programming_experience) = LOWER(?)")
        params.append(programming_experience.strip())
    if learning_preference and learning_preference.strip():
        clauses.append("LOWER(learning_preference) = LOWER(?)")
        params.append(learning_preference.strip())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append("(LOWER(student_id) LIKE LOWER(?) OR LOWER(name) LIKE LOWER(?))")
        params.extend([pattern, pattern])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session(db_path) as conn:
        total = int(
            conn.execute(f"SELECT COUNT(*) AS cnt FROM students {where_sql};", params).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"""
            SELECT student_id, name, course, semester, overall_score,
                   learning_preference, time_available_minutes, programming_experience, synthetic
            FROM students
            {where_sql}
            ORDER BY student_id ASC
            LIMIT ? OFFSET ?;
            """,
            [*params, limit, offset],
        ).fetchall()

    items = [
        {
            "student_id": r["student_id"],
            "name": r["name"],
            "course": r["course"],
            "semester": int(r["semester"]),
            "overall_score": float(r["overall_score"]),
            "learning_preference": r["learning_preference"],
            "time_available_minutes": _safe_int(r["time_available_minutes"], 60),
            "programming_experience": r["programming_experience"],
            "synthetic": bool(r["synthetic"]),
        }
        for r in rows
    ]
    return total, items


def append_tutor_message(
    *,
    student_id: str,
    role: str,
    message_text: str,
    topic_id: Optional[str] = None,
    intent: str = "explanation",
    verification_request_id: Optional[str] = None,
    release_decision: Optional[str] = None,
    released: bool = True,
    verification_report: Optional[Dict[str, Any]] = None,
    sources: Optional[List[Dict[str, Any]]] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist a student or verified tutor message in SQLite with student ownership."""
    now_iso = _utc_now_iso()
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        tid: Optional[str] = None
        if topic_id and topic_id.strip():
            tid, _ = _ensure_topic_exists(conn, topic_id)
        v_json = (
            json.dumps(verification_report, separators=(",", ":"), sort_keys=True)
            if verification_report is not None
            else None
        )
        s_json = json.dumps(sources or [], separators=(",", ":"), sort_keys=True)
        cursor = conn.execute(
            """
            INSERT INTO tutor_messages (
                student_id, role, message_text, topic_id, intent,
                verification_request_id, release_decision, released,
                verification_json, sources_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                sid,
                role,
                message_text,
                tid,
                intent,
                verification_request_id,
                release_decision,
                1 if released else 0,
                v_json,
                s_json,
                now_iso,
            ),
        )
        row = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE message_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert row is not None
    return {
        "message_id": int(row["message_id"]),
        "student_id": str(row["student_id"]),
        "role": str(row["role"]),
        "message_text": str(row["message_text"]),
        "topic_id": str(row["topic_id"]) if row["topic_id"] is not None else None,
        "intent": str(row["intent"]),
        "verification_request_id": (
            str(row["verification_request_id"])
            if row["verification_request_id"] is not None
            else None
        ),
        "release_decision": (
            str(row["release_decision"]) if row["release_decision"] is not None else None
        ),
        "released": bool(int(row["released"])),
        "verification_report": (
            json.loads(str(row["verification_json"])) if row["verification_json"] else None
        ),
        "sources": json.loads(str(row["sources_json"] or "[]")),
        "created_at": str(row["created_at"]),
    }


def list_tutor_messages(
    student_id: str,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return paginated tutor conversation history owned by student_id."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        total = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM tutor_messages WHERE student_id = ?;",
                (sid,),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE student_id = ?
            ORDER BY message_id ASC
            LIMIT ? OFFSET ?;
            """,
            (sid, limit, offset),
        ).fetchall()

    items = [
        {
            "message_id": int(r["message_id"]),
            "student_id": str(r["student_id"]),
            "role": str(r["role"]),
            "message_text": str(r["message_text"]),
            "topic_id": str(r["topic_id"]) if r["topic_id"] is not None else None,
            "intent": str(r["intent"]),
            "verification_request_id": (
                str(r["verification_request_id"])
                if r["verification_request_id"] is not None
                else None
            ),
            "release_decision": (
                str(r["release_decision"]) if r["release_decision"] is not None else None
            ),
            "released": bool(int(r["released"])),
            "verification_report": (
                json.loads(str(r["verification_json"])) if r["verification_json"] else None
            ),
            "sources": json.loads(str(r["sources_json"] or "[]")),
            "created_at": str(r["created_at"]),
        }
        for r in rows
    ]
    return total, items


def clear_tutor_messages(student_id: str, db_path: Optional[Union[str, Path]] = None) -> int:
    """Delete tutor conversation history for a single student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cursor = conn.execute("DELETE FROM tutor_messages WHERE student_id = ?;", (sid,))
        return int(cursor.rowcount)


QUALIFYING_STREAK_EVENT_TYPES = ("content_started", "content_completed", "quiz_attempted")


def _resolve_streak_timezone(
    timezone_name: Optional[str] = None,
    tz_offset_minutes: Optional[int] = None,
):
    """Resolve a tzinfo from IANA timezone name or explicit UTC offset minutes."""
    from datetime import timedelta, timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    raw_tz = (timezone_name or "UTC").strip() or "UTC"
    if raw_tz.upper() == "UTC":
        if tz_offset_minutes is not None:
            offset_label = f"UTC{tz_offset_minutes:+d}m" if tz_offset_minutes != 0 else "UTC"
            return timezone(timedelta(minutes=int(tz_offset_minutes))), offset_label
        return timezone.utc, "UTC"

    try:
        return ZoneInfo(raw_tz), raw_tz
    except ZoneInfoNotFoundError:
        # On platforms without system tzdata (e.g., Windows without tzdata package),
        # use the explicit browser tz_offset_minutes if supplied.
        if tz_offset_minutes is not None:
            return timezone(timedelta(minutes=int(tz_offset_minutes))), raw_tz
        raise ValueError(f"Unsupported or unknown timezone '{raw_tz}'.")


def _parse_utc_timestamp(raw_ts: str):
    """Parse an ISO-8601 or SQLite CURRENT_TIMESTAMP string into a UTC-aware datetime."""
    from datetime import datetime, timezone

    cleaned = (raw_ts or "").strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _streak_motivational_message(current_streak: int, completed_today: bool) -> str:
    if current_streak == 0:
        return "Start your learning streak today — complete a lesson or quiz to light the flame!"
    if not completed_today:
        return f"Keep your {current_streak}-day streak alive! Complete one learning activity today."
    if current_streak == 1:
        return "Great start! You completed today's learning goal — come back tomorrow to build momentum."
    if current_streak < 7:
        return f"{current_streak} days strong! Consistent daily practice locks in long-term mastery."
    return f"Unstoppable {current_streak}-day streak! Your daily discipline is paying off."


def get_student_learning_streak(
    student_id: str,
    timezone_name: Optional[str] = "UTC",
    tz_offset_minutes: Optional[int] = None,
    now_utc: Optional[Any] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Compute persistent, timezone-aware consecutive and longest learning streaks."""
    from datetime import datetime, timedelta, timezone

    if tz_offset_minutes is not None and not (-720 <= int(tz_offset_minutes) <= 840):
        raise ValueError("tz_offset_minutes must be between -720 and 840.")

    tzinfo, tz_label = _resolve_streak_timezone(
        timezone_name=timezone_name,
        tz_offset_minutes=tz_offset_minutes,
    )

    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    today_local = ref_utc.astimezone(tzinfo).date()

    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        event_rows = conn.execute(
            """
            SELECT created_at AS ts
            FROM engagement_events
            WHERE student_id = ?
              AND event_type IN ('content_started', 'content_completed', 'quiz_attempted');
            """,
            (sid,),
        ).fetchall()
        assessment_rows = conn.execute(
            """
            SELECT submitted_at AS ts
            FROM assessments
            WHERE student_id = ?;
            """,
            (sid,),
        ).fetchall()
        progress_rows = conn.execute(
            """
            SELECT COALESCE(last_accessed_at, updated_at) AS ts
            FROM learning_progress
            WHERE student_id = ?
              AND status IN ('in_progress', 'completed');
            """,
            (sid,),
        ).fetchall()

    active_dates = set()
    for row in (*event_rows, *assessment_rows, *progress_rows):
        parsed = _parse_utc_timestamp(str(row["ts"] or ""))
        if parsed is not None:
            active_dates.add(parsed.astimezone(tzinfo).date())

    completed_today = today_local in active_dates
    yesterday_local = today_local - timedelta(days=1)

    current_streak = 0
    cursor_day = today_local if completed_today else (yesterday_local if yesterday_local in active_dates else None)
    while cursor_day is not None and cursor_day in active_dates:
        current_streak += 1
        cursor_day = cursor_day - timedelta(days=1)

    longest_streak = 0
    run_len = 0
    prev_day = None
    for day in sorted(active_dates):
        if prev_day is not None and (day - prev_day).days == 1:
            run_len += 1
        else:
            run_len = 1
        if run_len > longest_streak:
            longest_streak = run_len
        prev_day = day

    last_7_days = []
    for offset in range(6, -1, -1):
        day = today_local - timedelta(days=offset)
        last_7_days.append(
            {
                "date": day.isoformat(),
                "day_label": day.strftime("%a"),
                "active": day in active_dates,
                "is_today": day == today_local,
            }
        )

    active_days_last_7 = sum(1 for item in last_7_days if item["active"])

    return {
        "student_id": sid,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "completed_today": completed_today,
        "active_days_last_7": active_days_last_7,
        "total_active_days": len(active_dates),
        "timezone": tz_label,
        "qualifying_activities": [
            "lesson_started",
            "lesson_progress_or_completed",
            "assessment_submitted",
        ],
        "last_7_days": last_7_days,
        "motivational_message": _streak_motivational_message(current_streak, completed_today),
    }


def get_student_by_id_db(
    student_id: str, db_path: Optional[Union[str, Path]] = None
) -> Optional[Dict[str, Any]]:
    """Fetch a single student record by student_id."""
    with db_session(db_path) as conn:
        r = conn.execute(
            """
            SELECT student_id, name, course, semester, overall_score,
                   learning_preference, time_available_minutes, programming_experience, synthetic
            FROM students
            WHERE student_id = ?;
            """,
            (student_id.strip(),),
        ).fetchone()
    if not r:
        return None
    return {
        "student_id": r["student_id"],
        "name": r["name"],
        "course": r["course"],
        "semester": int(r["semester"]),
        "overall_score": float(r["overall_score"]),
        "learning_preference": r["learning_preference"],
        "time_available_minutes": _safe_int(r["time_available_minutes"], 60),
        "programming_experience": r["programming_experience"],
        "synthetic": bool(r["synthetic"]),
    }


def list_content(
    db_path: Optional[Union[str, Path]] = None,
    limit: Optional[int] = 50,
    offset: int = 0,
    topic_id: Optional[str] = None,
    content_type: Optional[str] = None,
    difficulty: Optional[str] = None,
    source_type: Optional[str] = None,
    search: Optional[str] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total matching count and paginated learning content joined with topic metadata."""
    clauses: List[str] = []
    params: List[Any] = []

    if topic_id and topic_id.strip():
        clauses.append("LOWER(lc.topic_id) = LOWER(?)")
        params.append(topic_id.strip())
    if content_type and content_type.strip():
        clauses.append("LOWER(lc.content_type) = LOWER(?)")
        params.append(content_type.strip())
    if difficulty and difficulty.strip():
        clauses.append("LOWER(lc.difficulty) = LOWER(?)")
        params.append(difficulty.strip())
    if source_type and source_type.strip():
        clauses.append("LOWER(lc.source_type) = LOWER(?)")
        params.append(source_type.strip())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append(
            "(LOWER(lc.content_id) LIKE LOWER(?) OR LOWER(lc.title) LIKE LOWER(?) "
            "OR LOWER(lc.description) LIKE LOWER(?) OR LOWER(lc.learning_objective) LIKE LOWER(?))"
        )
        params.extend([pattern, pattern, pattern, pattern])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session(db_path) as conn:
        total = int(
            conn.execute(
                f"SELECT COUNT(*) AS cnt FROM learning_content lc {where_sql};",
                params,
            ).fetchone()["cnt"]
        )
        limit_sql = "LIMIT ? OFFSET ?" if limit is not None else ""
        query_params = [*params, limit, offset] if limit is not None else list(params)
        rows = conn.execute(
            f"""
            SELECT lc.content_id, lc.title, lc.topic_id, t.topic_name, t.subject,
                   lc.content_type, lc.difficulty, lc.estimated_minutes,
                   lc.description, lc.learning_objective,
                   lc.source_type, lc.source_name, lc.source_url, lc.synthetic
            FROM learning_content lc
            JOIN topics t ON t.topic_id = lc.topic_id
            {where_sql}
            ORDER BY lc.content_id ASC
            {limit_sql};
            """,
            query_params,
        ).fetchall()

    items = [
        {
            "content_id": r["content_id"],
            "title": r["title"],
            "topic_id": r["topic_id"],
            "topic_name": r["topic_name"],
            "subject": r["subject"],
            "content_type": r["content_type"],
            "difficulty": r["difficulty"],
            "estimated_minutes": _safe_int(r["estimated_minutes"], 30),
            "description": r["description"],
            "learning_objective": r["learning_objective"],
            "source_type": r["source_type"],
            "source_name": r["source_name"],
            "source_url": r["source_url"],
            "synthetic": bool(r["synthetic"]),
        }
        for r in rows
    ]
    return total, items


def append_tutor_message(
    *,
    student_id: str,
    role: str,
    message_text: str,
    topic_id: Optional[str] = None,
    intent: str = "explanation",
    verification_request_id: Optional[str] = None,
    release_decision: Optional[str] = None,
    released: bool = True,
    verification_report: Optional[Dict[str, Any]] = None,
    sources: Optional[List[Dict[str, Any]]] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist a student or verified tutor message in SQLite with student ownership."""
    now_iso = _utc_now_iso()
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        tid: Optional[str] = None
        if topic_id and topic_id.strip():
            tid, _ = _ensure_topic_exists(conn, topic_id)
        v_json = (
            json.dumps(verification_report, separators=(",", ":"), sort_keys=True)
            if verification_report is not None
            else None
        )
        s_json = json.dumps(sources or [], separators=(",", ":"), sort_keys=True)
        cursor = conn.execute(
            """
            INSERT INTO tutor_messages (
                student_id, role, message_text, topic_id, intent,
                verification_request_id, release_decision, released,
                verification_json, sources_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                sid,
                role,
                message_text,
                tid,
                intent,
                verification_request_id,
                release_decision,
                1 if released else 0,
                v_json,
                s_json,
                now_iso,
            ),
        )
        row = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE message_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert row is not None
    return {
        "message_id": int(row["message_id"]),
        "student_id": str(row["student_id"]),
        "role": str(row["role"]),
        "message_text": str(row["message_text"]),
        "topic_id": str(row["topic_id"]) if row["topic_id"] is not None else None,
        "intent": str(row["intent"]),
        "verification_request_id": (
            str(row["verification_request_id"])
            if row["verification_request_id"] is not None
            else None
        ),
        "release_decision": (
            str(row["release_decision"]) if row["release_decision"] is not None else None
        ),
        "released": bool(int(row["released"])),
        "verification_report": (
            json.loads(str(row["verification_json"])) if row["verification_json"] else None
        ),
        "sources": json.loads(str(row["sources_json"] or "[]")),
        "created_at": str(row["created_at"]),
    }


def list_tutor_messages(
    student_id: str,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return paginated tutor conversation history owned by student_id."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        total = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM tutor_messages WHERE student_id = ?;",
                (sid,),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE student_id = ?
            ORDER BY message_id ASC
            LIMIT ? OFFSET ?;
            """,
            (sid, limit, offset),
        ).fetchall()

    items = [
        {
            "message_id": int(r["message_id"]),
            "student_id": str(r["student_id"]),
            "role": str(r["role"]),
            "message_text": str(r["message_text"]),
            "topic_id": str(r["topic_id"]) if r["topic_id"] is not None else None,
            "intent": str(r["intent"]),
            "verification_request_id": (
                str(r["verification_request_id"])
                if r["verification_request_id"] is not None
                else None
            ),
            "release_decision": (
                str(r["release_decision"]) if r["release_decision"] is not None else None
            ),
            "released": bool(int(r["released"])),
            "verification_report": (
                json.loads(str(r["verification_json"])) if r["verification_json"] else None
            ),
            "sources": json.loads(str(r["sources_json"] or "[]")),
            "created_at": str(r["created_at"]),
        }
        for r in rows
    ]
    return total, items


def clear_tutor_messages(student_id: str, db_path: Optional[Union[str, Path]] = None) -> int:
    """Delete tutor conversation history for a single student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cursor = conn.execute("DELETE FROM tutor_messages WHERE student_id = ?;", (sid,))
        return int(cursor.rowcount)


QUALIFYING_STREAK_EVENT_TYPES = ("content_started", "content_completed", "quiz_attempted")


def _resolve_streak_timezone(
    timezone_name: Optional[str] = None,
    tz_offset_minutes: Optional[int] = None,
):
    """Resolve a tzinfo from IANA timezone name or explicit UTC offset minutes."""
    from datetime import timedelta, timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    raw_tz = (timezone_name or "UTC").strip() or "UTC"
    if raw_tz.upper() == "UTC":
        if tz_offset_minutes is not None:
            offset_label = f"UTC{tz_offset_minutes:+d}m" if tz_offset_minutes != 0 else "UTC"
            return timezone(timedelta(minutes=int(tz_offset_minutes))), offset_label
        return timezone.utc, "UTC"

    try:
        return ZoneInfo(raw_tz), raw_tz
    except ZoneInfoNotFoundError:
        # On platforms without system tzdata (e.g., Windows without tzdata package),
        # use the explicit browser tz_offset_minutes if supplied.
        if tz_offset_minutes is not None:
            return timezone(timedelta(minutes=int(tz_offset_minutes))), raw_tz
        raise ValueError(f"Unsupported or unknown timezone '{raw_tz}'.")


def _parse_utc_timestamp(raw_ts: str):
    """Parse an ISO-8601 or SQLite CURRENT_TIMESTAMP string into a UTC-aware datetime."""
    from datetime import datetime, timezone

    cleaned = (raw_ts or "").strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _streak_motivational_message(current_streak: int, completed_today: bool) -> str:
    if current_streak == 0:
        return "Start your learning streak today — complete a lesson or quiz to light the flame!"
    if not completed_today:
        return f"Keep your {current_streak}-day streak alive! Complete one learning activity today."
    if current_streak == 1:
        return "Great start! You completed today's learning goal — come back tomorrow to build momentum."
    if current_streak < 7:
        return f"{current_streak} days strong! Consistent daily practice locks in long-term mastery."
    return f"Unstoppable {current_streak}-day streak! Your daily discipline is paying off."


def get_student_learning_streak(
    student_id: str,
    timezone_name: Optional[str] = "UTC",
    tz_offset_minutes: Optional[int] = None,
    now_utc: Optional[Any] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Compute persistent, timezone-aware consecutive and longest learning streaks."""
    from datetime import datetime, timedelta, timezone

    if tz_offset_minutes is not None and not (-720 <= int(tz_offset_minutes) <= 840):
        raise ValueError("tz_offset_minutes must be between -720 and 840.")

    tzinfo, tz_label = _resolve_streak_timezone(
        timezone_name=timezone_name,
        tz_offset_minutes=tz_offset_minutes,
    )

    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    today_local = ref_utc.astimezone(tzinfo).date()

    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        event_rows = conn.execute(
            """
            SELECT created_at AS ts
            FROM engagement_events
            WHERE student_id = ?
              AND event_type IN ('content_started', 'content_completed', 'quiz_attempted');
            """,
            (sid,),
        ).fetchall()
        assessment_rows = conn.execute(
            """
            SELECT submitted_at AS ts
            FROM assessments
            WHERE student_id = ?;
            """,
            (sid,),
        ).fetchall()
        progress_rows = conn.execute(
            """
            SELECT COALESCE(last_accessed_at, updated_at) AS ts
            FROM learning_progress
            WHERE student_id = ?
              AND status IN ('in_progress', 'completed');
            """,
            (sid,),
        ).fetchall()

    active_dates = set()
    for row in (*event_rows, *assessment_rows, *progress_rows):
        parsed = _parse_utc_timestamp(str(row["ts"] or ""))
        if parsed is not None:
            active_dates.add(parsed.astimezone(tzinfo).date())

    completed_today = today_local in active_dates
    yesterday_local = today_local - timedelta(days=1)

    current_streak = 0
    cursor_day = today_local if completed_today else (yesterday_local if yesterday_local in active_dates else None)
    while cursor_day is not None and cursor_day in active_dates:
        current_streak += 1
        cursor_day = cursor_day - timedelta(days=1)

    longest_streak = 0
    run_len = 0
    prev_day = None
    for day in sorted(active_dates):
        if prev_day is not None and (day - prev_day).days == 1:
            run_len += 1
        else:
            run_len = 1
        if run_len > longest_streak:
            longest_streak = run_len
        prev_day = day

    last_7_days = []
    for offset in range(6, -1, -1):
        day = today_local - timedelta(days=offset)
        last_7_days.append(
            {
                "date": day.isoformat(),
                "day_label": day.strftime("%a"),
                "active": day in active_dates,
                "is_today": day == today_local,
            }
        )

    active_days_last_7 = sum(1 for item in last_7_days if item["active"])

    return {
        "student_id": sid,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "completed_today": completed_today,
        "active_days_last_7": active_days_last_7,
        "total_active_days": len(active_dates),
        "timezone": tz_label,
        "qualifying_activities": [
            "lesson_started",
            "lesson_progress_or_completed",
            "assessment_submitted",
        ],
        "last_7_days": last_7_days,
        "motivational_message": _streak_motivational_message(current_streak, completed_today),
    }


def get_content_by_id_db(
    content_id: str, db_path: Optional[Union[str, Path]] = None
) -> Optional[Dict[str, Any]]:
    """Fetch a single learning content item joined with its topic metadata."""
    with db_session(db_path) as conn:
        r = conn.execute(
            """
            SELECT lc.content_id, lc.title, lc.topic_id, t.topic_name, t.subject,
                   lc.content_type, lc.difficulty, lc.estimated_minutes,
                   lc.description, lc.learning_objective,
                   lc.source_type, lc.source_name, lc.source_url, lc.synthetic
            FROM learning_content lc
            JOIN topics t ON t.topic_id = lc.topic_id
            WHERE lc.content_id = ?;
            """,
            (content_id.strip(),),
        ).fetchone()
    if not r:
        return None
    return {
        "content_id": r["content_id"],
        "title": r["title"],
        "topic_id": r["topic_id"],
        "topic_name": r["topic_name"],
        "subject": r["subject"],
        "content_type": r["content_type"],
        "difficulty": r["difficulty"],
        "estimated_minutes": _safe_int(r["estimated_minutes"], 30),
        "description": r["description"],
        "learning_objective": r["learning_objective"],
        "source_type": r["source_type"],
        "source_name": r["source_name"],
        "source_url": r["source_url"],
        "synthetic": bool(r["synthetic"]),
    }


def list_topics_db(db_path: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    """Return all topics ordered by topic_id."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT topic_id, topic_name, subject, description, difficulty, prerequisite_topic_ids
            FROM topics
            ORDER BY topic_id ASC;
            """
        ).fetchall()
    return [dict(r) for r in rows]


def list_student_progress(
    student_id: str,
    db_path: Optional[Union[str, Path]] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total matching count and paginated learning progress for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        clauses: List[str] = ["lp.student_id = ?"]
        params: List[Any] = [sid]
        if status and status.strip():
            clauses.append("lp.status = ?")
            params.append(status.strip())
        where_sql = f"WHERE {' AND '.join(clauses)}"

        total = int(
            conn.execute(
                f"SELECT COUNT(*) AS cnt FROM learning_progress lp {where_sql};",
                params,
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"""
            SELECT lp.progress_id, lp.student_id, lp.content_id, lc.title AS content_title,
                   lp.topic_id, t.topic_name, lp.status, lp.progress_percent,
                   lp.time_spent_minutes, lp.last_accessed_at, lp.updated_at, lp.completed_at
            FROM learning_progress lp
            JOIN learning_content lc ON lc.content_id = lp.content_id
            JOIN topics t ON t.topic_id = lp.topic_id
            {where_sql}
            ORDER BY lp.updated_at DESC, lp.progress_id DESC
            LIMIT ? OFFSET ?;
            """,
            [*params, limit, offset],
        ).fetchall()

    return total, [_row_to_progress_dict(r) for r in rows]


def _fetch_progress_row(conn: sqlite3.Connection, student_id: str, content_id: str) -> sqlite3.Row:
    row = conn.execute(
        """
        SELECT lp.progress_id, lp.student_id, lp.content_id, lc.title AS content_title,
               lp.topic_id, t.topic_name, lp.status, lp.progress_percent,
               lp.time_spent_minutes, lp.last_accessed_at, lp.updated_at, lp.completed_at
        FROM learning_progress lp
        JOIN learning_content lc ON lc.content_id = lp.content_id
        JOIN topics t ON t.topic_id = lp.topic_id
        WHERE lp.student_id = ? AND lp.content_id = ?;
        """,
        (student_id, content_id),
    ).fetchone()
    assert row is not None
    return row


def upsert_student_progress(
    student_id: str,
    content_id: str,
    status: str,
    progress_percent: float,
    time_spent_minutes: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create or update learning progress for a (student_id, content_id) pair transactionally."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cid, tid = _get_content_topic_id(conn, content_id)
        now_iso = _utc_now_iso()
        completed_at = now_iso if status == "completed" else None

        conn.execute(
            """
            INSERT INTO learning_progress (
                student_id, content_id, topic_id, status, progress_percent,
                time_spent_minutes, last_accessed_at, updated_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id, content_id) DO UPDATE SET
                topic_id = excluded.topic_id,
                status = excluded.status,
                progress_percent = excluded.progress_percent,
                time_spent_minutes = excluded.time_spent_minutes,
                last_accessed_at = excluded.last_accessed_at,
                updated_at = excluded.updated_at,
                completed_at = CASE
                    WHEN excluded.status = 'completed' THEN COALESCE(learning_progress.completed_at, excluded.completed_at)
                    ELSE NULL
                END;
            """,
            (sid, cid, tid, status, float(progress_percent), int(time_spent_minutes), now_iso, now_iso, completed_at),
        )
        row = _fetch_progress_row(conn, sid, cid)
    return _row_to_progress_dict(row)


def patch_student_progress(
    student_id: str,
    content_id: str,
    status: Optional[str] = None,
    progress_percent: Optional[float] = None,
    time_spent_minutes: Optional[int] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Partially update existing learning progress without overwriting unspecified fields."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cid, _ = _get_content_topic_id(conn, content_id)

        existing = conn.execute(
            """
            SELECT status, progress_percent, time_spent_minutes, completed_at
            FROM learning_progress
            WHERE student_id = ? AND content_id = ?;
            """,
            (sid, cid),
        ).fetchone()
        if not existing:
            raise ProgressNotFoundDBError(
                f"Progress record for student '{sid}' and content '{cid}' not found."
            )

        new_status = status if status is not None else str(existing["status"])
        new_percent = (
            float(progress_percent) if progress_percent is not None else float(existing["progress_percent"])
        )
        new_time = (
            int(time_spent_minutes) if time_spent_minutes is not None else int(existing["time_spent_minutes"])
        )
        now_iso = _utc_now_iso()

        if new_status == "completed":
            new_completed_at = existing["completed_at"] or now_iso
        elif status is not None and status != "completed":
            new_completed_at = None
        else:
            new_completed_at = existing["completed_at"]

        conn.execute(
            """
            UPDATE learning_progress
            SET status = ?,
                progress_percent = ?,
                time_spent_minutes = ?,
                last_accessed_at = ?,
                updated_at = ?,
                completed_at = ?
            WHERE student_id = ? AND content_id = ?;
            """,
            (new_status, new_percent, new_time, now_iso, now_iso, new_completed_at, sid, cid),
        )
        row = _fetch_progress_row(conn, sid, cid)
    return _row_to_progress_dict(row)


def create_engagement_event(
    student_id: str,
    event_type: str,
    content_id: Optional[str] = None,
    duration_seconds: int = 0,
    metadata: Optional[Dict[str, Any]] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Append an engagement event record transactionally."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cid: Optional[str] = None
        tid: Optional[str] = None
        if content_id is not None and content_id.strip():
            cid, tid = _get_content_topic_id(conn, content_id)

        now_iso = _utc_now_iso()
        metadata_json = json.dumps(metadata or {}, separators=(",", ":"), sort_keys=True)

        cursor = conn.execute(
            """
            INSERT INTO engagement_events (
                student_id, content_id, topic_id, event_type,
                duration_seconds, metadata_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (sid, cid, tid, event_type, int(duration_seconds), metadata_json, now_iso),
        )
        row = conn.execute(
            """
            SELECT event_id, student_id, content_id, topic_id, event_type,
                   duration_seconds, metadata_json, created_at
            FROM engagement_events
            WHERE event_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert row is not None
    return _row_to_event_dict(row)


def list_engagement_events(
    student_id: str,
    db_path: Optional[Union[str, Path]] = None,
    event_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total matching count and paginated append-only engagement events for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        clauses: List[str] = ["student_id = ?"]
        params: List[Any] = [sid]
        if event_type and event_type.strip():
            clauses.append("event_type = ?")
            params.append(event_type.strip())
        where_sql = f"WHERE {' AND '.join(clauses)}"

        total = int(
            conn.execute(
                f"SELECT COUNT(*) AS cnt FROM engagement_events {where_sql};",
                params,
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"""
            SELECT event_id, student_id, content_id, topic_id, event_type,
                   duration_seconds, metadata_json, created_at
            FROM engagement_events
            {where_sql}
            ORDER BY created_at DESC, event_id DESC
            LIMIT ? OFFSET ?;
            """,
            [*params, limit, offset],
        ).fetchall()

    return total, [_row_to_event_dict(r) for r in rows]


def _ensure_topic_exists(conn: sqlite3.Connection, topic_id: str) -> Tuple[str, str]:
    tid = topic_id.strip()
    row = conn.execute(
        "SELECT topic_id, topic_name FROM topics WHERE topic_id = ?;",
        (tid,),
    ).fetchone()
    if not row:
        raise TopicNotFoundDBError(f"Topic '{tid}' not found.")
    return str(row["topic_id"]), str(row["topic_name"])


def _row_to_assessment_dict(r: sqlite3.Row, duplicate: bool = False) -> Dict[str, Any]:
    return {
        "assessment_id": int(r["assessment_id"]),
        "student_id": r["student_id"],
        "topic_id": r["topic_id"],
        "topic_name": r["topic_name"],
        "content_id": r["content_id"],
        "questions_attempted": int(r["questions_attempted"]),
        "questions_correct": int(r["questions_correct"]),
        "assessment_score": float(r["assessment_score"]),
        "previous_mastery_score": (
            float(r["previous_mastery_score"]) if r["previous_mastery_score"] is not None else None
        ),
        "updated_mastery_score": float(r["updated_mastery_score"]),
        "previous_mastery_level": r["previous_mastery_level"],
        "updated_mastery_level": r["updated_mastery_level"],
        "idempotency_key": r["idempotency_key"],
        "submitted_at": r["submitted_at"],
        "duplicate": duplicate,
    }


def submit_student_assessment(
    student_id: str,
    topic_id: str,
    questions_attempted: int,
    questions_correct: int,
    content_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist an assessment, update topic mastery + overall score, and log engagement transactionally.

    Mastery Update Rule (deterministic EWMA):
    - submission_score = round((questions_correct / questions_attempted) * 100.0, 1)
    - If prior topic mastery exists: updated_score = round(0.40 * prior + 0.60 * submission_score, 1)
    - Otherwise: updated_score = submission_score
    - Level: >=80.0 mastery, >=60.0 developing, <60.0 weakness
    """
    if questions_attempted < 1:
        raise ValueError("questions_attempted must be at least 1.")
    if questions_correct < 0 or questions_correct > questions_attempted:
        raise ValueError("questions_correct must be between 0 and questions_attempted.")

    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None

    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        tid, _topic_name = _ensure_topic_exists(conn, topic_id)
        cid: Optional[str] = None
        if content_id is not None and content_id.strip():
            cid, _ = _get_content_topic_id(conn, content_id)

        if clean_key is not None:
            existing_idem = conn.execute(
                """
                SELECT a.assessment_id, a.student_id, a.topic_id, t.topic_name, a.content_id,
                       a.questions_attempted, a.questions_correct, a.assessment_score,
                       a.previous_mastery_score, a.updated_mastery_score,
                       a.previous_mastery_level, a.updated_mastery_level,
                       a.idempotency_key, a.submitted_at
                FROM assessments a
                JOIN topics t ON t.topic_id = a.topic_id
                WHERE a.student_id = ? AND a.idempotency_key = ?;
                """,
                (sid, clean_key),
            ).fetchone()
            if existing_idem:
                return _row_to_assessment_dict(existing_idem, duplicate=True)

        submission_score = round((questions_correct / questions_attempted) * 100.0, 1)
        perf_row = conn.execute(
            """
            SELECT assessment_score, mastery_level, questions_attempted, questions_correct
            FROM student_topic_performance
            WHERE student_id = ? AND topic_id = ?;
            """,
            (sid, tid),
        ).fetchone()

        if perf_row:
            prev_score: Optional[float] = float(perf_row["assessment_score"])
            prev_level: Optional[str] = str(perf_row["mastery_level"])
            updated_score = round((0.40 * prev_score) + (0.60 * submission_score), 1)
            total_attempted = int(perf_row["questions_attempted"]) + questions_attempted
            total_correct = int(perf_row["questions_correct"]) + questions_correct
        else:
            prev_score = None
            prev_level = None
            updated_score = submission_score
            total_attempted = questions_attempted
            total_correct = questions_correct

        updated_level = classify_mastery_level(updated_score)
        now_iso = _utc_now_iso()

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
            (sid, tid, updated_score, updated_level, total_attempted, total_correct),
        )

        avg_row = conn.execute(
            "SELECT ROUND(AVG(assessment_score), 1) AS avg_score FROM student_topic_performance WHERE student_id = ?;",
            (sid,),
        ).fetchone()
        if avg_row and avg_row["avg_score"] is not None:
            conn.execute(
                "UPDATE students SET overall_score = ? WHERE student_id = ?;",
                (float(avg_row["avg_score"]), sid),
            )

        cursor = conn.execute(
            """
            INSERT INTO assessments (
                student_id, topic_id, content_id, questions_attempted, questions_correct,
                assessment_score, previous_mastery_score, updated_mastery_score,
                previous_mastery_level, updated_mastery_level, idempotency_key, submitted_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                sid,
                tid,
                cid,
                int(questions_attempted),
                int(questions_correct),
                submission_score,
                prev_score,
                updated_score,
                prev_level,
                updated_level,
                clean_key,
                now_iso,
            ),
        )

        meta_json = json.dumps(
            {
                "assessment_id": cursor.lastrowid,
                "topic_id": tid,
                "submission_score": submission_score,
                "updated_mastery_score": updated_score,
                "updated_mastery_level": updated_level,
            },
            separators=(",", ":"),
            sort_keys=True,
        )
        conn.execute(
            """
            INSERT INTO engagement_events (
                student_id, content_id, topic_id, event_type,
                duration_seconds, metadata_json, created_at
            )
            VALUES (?, ?, ?, 'quiz_attempted', 0, ?, ?);
            """,
            (sid, cid, tid, meta_json, now_iso),
        )

        saved = conn.execute(
            """
            SELECT a.assessment_id, a.student_id, a.topic_id, t.topic_name, a.content_id,
                   a.questions_attempted, a.questions_correct, a.assessment_score,
                   a.previous_mastery_score, a.updated_mastery_score,
                   a.previous_mastery_level, a.updated_mastery_level,
                   a.idempotency_key, a.submitted_at
            FROM assessments a
            JOIN topics t ON t.topic_id = a.topic_id
            WHERE a.assessment_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert saved is not None
    return _row_to_assessment_dict(saved, duplicate=False)


def list_student_assessments(
    student_id: str,
    db_path: Optional[Union[str, Path]] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total count and paginated assessment history for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        total = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM assessments WHERE student_id = ?;",
                (sid,),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            """
            SELECT a.assessment_id, a.student_id, a.topic_id, t.topic_name, a.content_id,
                   a.questions_attempted, a.questions_correct, a.assessment_score,
                   a.previous_mastery_score, a.updated_mastery_score,
                   a.previous_mastery_level, a.updated_mastery_level,
                   a.idempotency_key, a.submitted_at
            FROM assessments a
            JOIN topics t ON t.topic_id = a.topic_id
            WHERE a.student_id = ?
            ORDER BY a.submitted_at DESC, a.assessment_id DESC
            LIMIT ? OFFSET ?;
            """,
            (sid, limit, offset),
        ).fetchall()

    return total, [_row_to_assessment_dict(r, duplicate=False) for r in rows]


def list_topic_questions(
    topic_id: str,
    limit: int = 20,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Return topic name and questions WITHOUT correct_option or explanation."""
    with db_session(db_path) as conn:
        tid, topic_name = _ensure_topic_exists(conn, topic_id)
        rows = conn.execute(
            """
            SELECT question_id, topic_id, question_text,
                   option_a, option_b, option_c, option_d,
                   difficulty, synthetic, source_note
            FROM questions
            WHERE topic_id = ?
            ORDER BY question_id ASC
            LIMIT ?;
            """,
            (tid, limit),
        ).fetchall()

    items: List[Dict[str, Any]] = []
    for r in rows:
        items.append(
            {
                "question_id": str(r["question_id"]),
                "topic_id": str(r["topic_id"]),
                "question_text": str(r["question_text"]),
                "options": {
                    "A": str(r["option_a"]),
                    "B": str(r["option_b"]),
                    "C": str(r["option_c"]),
                    "D": str(r["option_d"]),
                },
                "difficulty": str(r["difficulty"]),
                "synthetic": bool(int(r["synthetic"])),
                "source_note": str(r["source_note"]),
            }
        )
    return topic_name, items


def grade_and_submit_student_assessment(
    student_id: str,
    topic_id: str,
    answers: List[Dict[str, str]],
    content_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Validate answers against the SQLite question bank, grade server-side, and persist mastery."""
    if not answers:
        raise ValueError("At least one question answer must be submitted.")

    seen_qids: set[str] = set()
    normalized_answers: List[Tuple[str, str]] = []
    for item in answers:
        qid = str(item.get("question_id") or "").strip()
        selected = str(item.get("selected_option") or "").strip().upper()
        if not qid:
            raise ValueError("Each answer must include a non-empty question_id.")
        if qid in seen_qids:
            raise ValueError(f"Duplicate answer submitted for question '{qid}'.")
        if selected not in {"A", "B", "C", "D"}:
            raise ValueError(f"Invalid selected_option '{selected}' for question '{qid}'.")
        seen_qids.add(qid)
        normalized_answers.append((qid, selected))

    with db_session(db_path) as conn:
        _ensure_student_exists(conn, student_id)
        tid, _topic_name = _ensure_topic_exists(conn, topic_id)
        placeholders = ",".join("?" for _ in normalized_answers)
        q_rows = conn.execute(
            f"""
            SELECT question_id, topic_id, question_text, correct_option, explanation
            FROM questions
            WHERE question_id IN ({placeholders});
            """,
            tuple(qid for qid, _ in normalized_answers),
        ).fetchall()

    q_map = {str(r["question_id"]): r for r in q_rows}
    missing_qids = [qid for qid, _ in normalized_answers if qid not in q_map]
    if missing_qids:
        raise ValueError(f"Invalid question_id(s): {', '.join(missing_qids)}.")

    question_results: List[Dict[str, Any]] = []
    correct_count = 0
    for qid, selected in normalized_answers:
        q_row = q_map[qid]
        if str(q_row["topic_id"]) != tid:
            raise ValueError(
                f"Question '{qid}' belongs to topic '{q_row['topic_id']}', not '{tid}'."
            )
        correct_opt = str(q_row["correct_option"]).strip().upper()
        is_correct = selected == correct_opt
        if is_correct:
            correct_count += 1
        question_results.append(
            {
                "question_id": qid,
                "question_text": str(q_row["question_text"]),
                "selected_option": selected,
                "correct_option": correct_opt,
                "is_correct": is_correct,
                "explanation": str(q_row["explanation"]),
            }
        )

    record = submit_student_assessment(
        student_id=student_id,
        topic_id=tid,
        questions_attempted=len(normalized_answers),
        questions_correct=correct_count,
        content_id=content_id,
        idempotency_key=idempotency_key,
        db_path=db_path,
    )
    record["question_results"] = question_results
    return record


def hash_revision_owner_token(owner_token: str) -> str:
    """Hash an owner capability token for SQLite storage."""
    return hashlib.sha256(owner_token.encode("utf-8")).hexdigest()


def _constant_time_token_match(stored_hash: str, owner_token: str) -> bool:
    """Compare a stored owner-token hash with the presented capability in constant time."""
    candidate_hash = hash_revision_owner_token(owner_token)
    return hmac.compare_digest(stored_hash, candidate_hash)


def create_revision_chain(
    *,
    chain_id: str,
    owner_token: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create a new bearer-capability chain with a retention expiry."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=get_revision_retention_days())
    now_iso = now.isoformat(timespec="seconds")
    expires_iso = expires.isoformat(timespec="seconds")
    owner_token_hash = hash_revision_owner_token(owner_token)
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO verification_revision_chains (
                chain_id, owner_token_hash, created_at, expires_at
            )
            VALUES (?, ?, ?, ?);
            """,
            (chain_id, owner_token_hash, now_iso, expires_iso),
        )
    return {"chain_id": chain_id, "created_at": now_iso, "expires_at": expires_iso}


def _authorize_revision_chain(
    *,
    chain_id: str,
    owner_token: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Authorize a chain without revealing whether a different chain ID exists."""
    if not owner_token or not owner_token.strip():
        return "missing", None
    presented = owner_token.strip()
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT chain_id, owner_token_hash, created_at, expires_at
            FROM verification_revision_chains
            WHERE chain_id = ?;
            """,
            (chain_id,),
        ).fetchone()
    if row is None:
        return "invalid", None
    stored_hash = str(row["owner_token_hash"])
    if not _constant_time_token_match(stored_hash, presented):
        return "invalid", None
    expires_at = str(row["expires_at"])
    try:
        expires = datetime.fromisoformat(expires_at)
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
    except ValueError:
        return "invalid", None
    if expires <= datetime.now(timezone.utc):
        return "expired", {"expires_at": expires_at}
    return "authorized", {
        "chain_id": str(row["chain_id"]),
        "created_at": str(row["created_at"]),
        "expires_at": expires_at,
    }


def record_verification_revision(
    *,
    revision_id: str,
    chain_id: str,
    parent_revision_id: Optional[str],
    original_response_text: str,
    revised_response_text: str,
    source_context: Optional[str],
    original_result: Dict[str, Any],
    revised_result: Dict[str, Any],
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist an immutable before/after PS-2 verification revision audit."""
    now_iso = _utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO verification_revisions (
                revision_uuid, chain_id, parent_revision_id, original_response_text,
                revised_response_text, source_context,
                original_result_json, revised_result_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                revision_id,
                chain_id,
                parent_revision_id,
                original_response_text,
                revised_response_text,
                source_context,
                json.dumps(original_result, separators=(",", ":"), sort_keys=True),
                json.dumps(revised_result, separators=(",", ":"), sort_keys=True),
                now_iso,
            ),
        )
        row = conn.execute(
            """
            SELECT revision_uuid, chain_id, parent_revision_id,
                   original_response_text, revised_response_text, source_context,
                   original_result_json, revised_result_json, created_at
            FROM verification_revisions
            WHERE revision_uuid = ?;
            """,
            (revision_id,),
        ).fetchone()
    return {
        "revision_id": str(row["revision_uuid"]),
        "chain_id": str(row["chain_id"]),
        "parent_revision_id": row["parent_revision_id"],
        "original_response_text": str(row["original_response_text"]),
        "revised_response_text": str(row["revised_response_text"]),
        "source_context": row["source_context"],
        "original_result": json.loads(str(row["original_result_json"])),
        "revised_result": json.loads(str(row["revised_result_json"])),
        "created_at": str(row["created_at"]),
    }


def get_authorized_verification_revision(
    *,
    revision_id: str,
    owner_token: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Retrieve one revision only after its chain capability is authorized."""
    if not owner_token or not owner_token.strip():
        return "missing", None
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT revision_uuid, chain_id, parent_revision_id,
                   original_response_text, revised_response_text, source_context,
                   original_result_json, revised_result_json, created_at
            FROM verification_revisions
            WHERE revision_uuid = ?;
            """,
            (revision_id,),
        ).fetchone()
    if row is None:
        with db_session(db_path) as conn:
            chain_rows = conn.execute(
                "SELECT owner_token_hash FROM verification_revision_chains;"
            ).fetchall()
        candidate_matches = any(
            _constant_time_token_match(str(chain_row["owner_token_hash"]), owner_token)
            for chain_row in chain_rows
        )
        if not candidate_matches:
            return "invalid", None
        return "not_found", None
    auth_status, _ = _authorize_revision_chain(
        chain_id=str(row["chain_id"]),
        owner_token=owner_token,
        db_path=db_path,
    )
    if auth_status != "authorized":
        return auth_status, None
    return "authorized", {
        "revision_id": str(row["revision_uuid"]),
        "chain_id": str(row["chain_id"]),
        "parent_revision_id": row["parent_revision_id"],
        "original_response_text": str(row["original_response_text"]),
        "revised_response_text": str(row["revised_response_text"]),
        "source_context": row["source_context"],
        "original_result": json.loads(str(row["original_result_json"])),
        "revised_result": json.loads(str(row["revised_result_json"])),
        "created_at": str(row["created_at"]),
    }


def get_authorized_parent_revision(
    *,
    revision_id: str,
    chain_id: str,
    owner_token: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Validate parent existence, chain membership, and capability authorization."""
    auth_status, chain = _authorize_revision_chain(
        chain_id=chain_id,
        owner_token=owner_token,
        db_path=db_path,
    )
    if auth_status != "authorized":
        return auth_status, None
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT revision_uuid, chain_id, parent_revision_id,
                   original_response_text, revised_response_text,
                   source_context, original_result_json, revised_result_json, created_at
            FROM verification_revisions
            WHERE revision_uuid = ?;
            """,
            (revision_id,),
        ).fetchone()
    if row is None:
        return "not_found", None
    if str(row["chain_id"]) != chain_id:
        return "invalid_parent", None
    return "authorized", {
        "revision_id": str(row["revision_uuid"]),
        "chain_id": str(row["chain_id"]),
        "parent_revision_id": row["parent_revision_id"],
        "original_response_text": str(row["original_response_text"]),
        "revised_response_text": str(row["revised_response_text"]),
        "source_context": row["source_context"],
        "original_result": json.loads(str(row["original_result_json"])),
        "revised_result": json.loads(str(row["revised_result_json"])),
        "created_at": str(row["created_at"]),
        "expires_at": chain["expires_at"] if chain else None,
    }


def delete_authorized_revision_chain(
    *,
    chain_id: str,
    owner_token: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[str, int]:
    """Delete a chain and every associated revision transactionally."""
    auth_status, _ = _authorize_revision_chain(
        chain_id=chain_id,
        owner_token=owner_token,
        db_path=db_path,
    )
    if auth_status != "authorized":
        return auth_status, 0
    with db_session(db_path) as conn:
        revision_count = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM verification_revisions WHERE chain_id = ?;",
                (chain_id,),
            ).fetchone()["c"]
        )
        conn.execute(
            "DELETE FROM verification_revisions WHERE chain_id = ?;",
            (chain_id,),
        )
        conn.execute(
            "DELETE FROM verification_revision_chains WHERE chain_id = ?;",
            (chain_id,),
        )
    return "deleted", revision_count


def cleanup_expired_revision_chains(
    db_path: Optional[Union[str, Path]] = None,
) -> int:
    """Transactionally delete expired chains and all associated revision text."""
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    deleted = 0
    with db_session(db_path) as conn:
        expired = conn.execute(
            """
            SELECT chain_id
            FROM verification_revision_chains
            WHERE expires_at <= ?;
            """,
            (now_iso,),
        ).fetchall()
        for row in expired:
            chain_id = str(row["chain_id"])
            conn.execute(
                "DELETE FROM verification_revisions WHERE chain_id = ?;",
                (chain_id,),
            )
            conn.execute(
                "DELETE FROM verification_revision_chains WHERE chain_id = ?;",
                (chain_id,),
            )
            deleted += 1
    return deleted


def get_pre_delivery_by_idempotency_key(
    idempotency_key: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Return a previously stored pre-delivery verification record by idempotency_key."""
    clean_key = (idempotency_key or "").strip()
    if not clean_key:
        return None
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT verification_id, request_id, idempotency_key, source_system, content_key,
                   version, parent_request_id, reliability_score, verdict, release_decision,
                   released, regeneration_requested, policy_json, result_json, created_at
            FROM pre_delivery_verifications
            WHERE idempotency_key = ?;
            """,
            (clean_key,),
        ).fetchone()
    if not row:
        return None
    payload = json.loads(str(row["result_json"]))
    payload["duplicate"] = True
    return payload


def record_pre_delivery_verification(
    *,
    request_id: str,
    idempotency_key: Optional[str],
    source_system: str,
    content_key: str,
    parent_request_id: Optional[str],
    response_text: str,
    reliability_score: float,
    verdict: str,
    release_decision: str,
    released: bool,
    regeneration_requested: bool,
    policy_dict: Dict[str, Any],
    result_payload: Dict[str, Any],
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist a pre-delivery verification audit record with monotonic version tracking."""
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    now_iso = _utc_now_iso()

    with db_session(db_path) as conn:
        ver_row = conn.execute(
            """
            SELECT COALESCE(MAX(version), 0) AS max_ver
            FROM pre_delivery_verifications
            WHERE source_system = ? AND content_key = ?;
            """,
            (source_system.strip(), content_key.strip()),
        ).fetchone()
        next_version = int(ver_row["max_ver"]) + 1 if ver_row else 1

        stored_payload = dict(result_payload)
        stored_payload["request_id"] = request_id
        stored_payload["idempotency_key"] = clean_key
        stored_payload["source_system"] = source_system.strip()
        stored_payload["content_key"] = content_key.strip()
        stored_payload["version"] = next_version
        stored_payload["parent_request_id"] = parent_request_id
        stored_payload["created_at"] = now_iso
        stored_payload["duplicate"] = False

        conn.execute(
            """
            INSERT INTO pre_delivery_verifications (
                request_id, idempotency_key, source_system, content_key, version,
                parent_request_id, response_text, reliability_score, verdict,
                release_decision, released, regeneration_requested,
                policy_json, result_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                request_id,
                clean_key,
                source_system.strip(),
                content_key.strip(),
                next_version,
                parent_request_id,
                response_text,
                float(reliability_score),
                verdict,
                release_decision,
                1 if released else 0,
                1 if regeneration_requested else 0,
                json.dumps(policy_dict, separators=(",", ":"), sort_keys=True),
                json.dumps(stored_payload, separators=(",", ":"), sort_keys=True),
                now_iso,
            ),
        )
    return stored_payload


def list_pre_delivery_history(
    *,
    source_system: Optional[str] = None,
    content_key: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return paginated audit history of pre-delivery verification records."""
    clauses: List[str] = []
    params: List[Any] = []
    if source_system and source_system.strip():
        clauses.append("source_system = ?")
        params.append(source_system.strip())
    if content_key and content_key.strip():
        clauses.append("content_key = ?")
        params.append(content_key.strip())
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session(db_path) as conn:
        total = int(
            conn.execute(
                f"SELECT COUNT(*) AS cnt FROM pre_delivery_verifications {where_sql};",
                tuple(params),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"""
            SELECT request_id, idempotency_key, source_system, content_key, version,
                   parent_request_id, reliability_score, verdict, release_decision,
                   released, regeneration_requested, created_at
            FROM pre_delivery_verifications
            {where_sql}
            ORDER BY version DESC, verification_id DESC
            LIMIT ? OFFSET ?;
            """,
            tuple(params + [limit, offset]),
        ).fetchall()

    items = [
        {
            "request_id": str(r["request_id"]),
            "idempotency_key": str(r["idempotency_key"]) if r["idempotency_key"] is not None else None,
            "source_system": str(r["source_system"]),
            "content_key": str(r["content_key"]),
            "version": int(r["version"]),
            "parent_request_id": str(r["parent_request_id"]) if r["parent_request_id"] is not None else None,
            "reliability_score": float(r["reliability_score"]),
            "verdict": str(r["verdict"]),
            "release_decision": str(r["release_decision"]),
            "released": bool(int(r["released"])),
            "regeneration_requested": bool(int(r["regeneration_requested"])),
            "created_at": str(r["created_at"]),
        }
        for r in rows
    ]
    return total, items


def append_tutor_message(
    *,
    student_id: str,
    role: str,
    message_text: str,
    topic_id: Optional[str] = None,
    intent: str = "explanation",
    verification_request_id: Optional[str] = None,
    release_decision: Optional[str] = None,
    released: bool = True,
    verification_report: Optional[Dict[str, Any]] = None,
    sources: Optional[List[Dict[str, Any]]] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist a student or verified tutor message in SQLite with student ownership."""
    now_iso = _utc_now_iso()
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        tid: Optional[str] = None
        if topic_id and topic_id.strip():
            tid, _ = _ensure_topic_exists(conn, topic_id)
        v_json = (
            json.dumps(verification_report, separators=(",", ":"), sort_keys=True)
            if verification_report is not None
            else None
        )
        s_json = json.dumps(sources or [], separators=(",", ":"), sort_keys=True)
        cursor = conn.execute(
            """
            INSERT INTO tutor_messages (
                student_id, role, message_text, topic_id, intent,
                verification_request_id, release_decision, released,
                verification_json, sources_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                sid,
                role,
                message_text,
                tid,
                intent,
                verification_request_id,
                release_decision,
                1 if released else 0,
                v_json,
                s_json,
                now_iso,
            ),
        )
        row = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE message_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert row is not None
    return {
        "message_id": int(row["message_id"]),
        "student_id": str(row["student_id"]),
        "role": str(row["role"]),
        "message_text": str(row["message_text"]),
        "topic_id": str(row["topic_id"]) if row["topic_id"] is not None else None,
        "intent": str(row["intent"]),
        "verification_request_id": (
            str(row["verification_request_id"])
            if row["verification_request_id"] is not None
            else None
        ),
        "release_decision": (
            str(row["release_decision"]) if row["release_decision"] is not None else None
        ),
        "released": bool(int(row["released"])),
        "verification_report": (
            json.loads(str(row["verification_json"])) if row["verification_json"] else None
        ),
        "sources": json.loads(str(row["sources_json"] or "[]")),
        "created_at": str(row["created_at"]),
    }


def list_tutor_messages(
    student_id: str,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return paginated tutor conversation history owned by student_id."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        total = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM tutor_messages WHERE student_id = ?;",
                (sid,),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE student_id = ?
            ORDER BY message_id ASC
            LIMIT ? OFFSET ?;
            """,
            (sid, limit, offset),
        ).fetchall()

    items = [
        {
            "message_id": int(r["message_id"]),
            "student_id": str(r["student_id"]),
            "role": str(r["role"]),
            "message_text": str(r["message_text"]),
            "topic_id": str(r["topic_id"]) if r["topic_id"] is not None else None,
            "intent": str(r["intent"]),
            "verification_request_id": (
                str(r["verification_request_id"])
                if r["verification_request_id"] is not None
                else None
            ),
            "release_decision": (
                str(r["release_decision"]) if r["release_decision"] is not None else None
            ),
            "released": bool(int(r["released"])),
            "verification_report": (
                json.loads(str(r["verification_json"])) if r["verification_json"] else None
            ),
            "sources": json.loads(str(r["sources_json"] or "[]")),
            "created_at": str(r["created_at"]),
        }
        for r in rows
    ]
    return total, items


def clear_tutor_messages(student_id: str, db_path: Optional[Union[str, Path]] = None) -> int:
    """Delete tutor conversation history for a single student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cursor = conn.execute("DELETE FROM tutor_messages WHERE student_id = ?;", (sid,))
        return int(cursor.rowcount)


QUALIFYING_STREAK_EVENT_TYPES = ("content_started", "content_completed", "quiz_attempted")


def _resolve_streak_timezone(
    timezone_name: Optional[str] = None,
    tz_offset_minutes: Optional[int] = None,
):
    """Resolve a tzinfo from IANA timezone name or explicit UTC offset minutes."""
    from datetime import timedelta, timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    raw_tz = (timezone_name or "UTC").strip() or "UTC"
    if raw_tz.upper() == "UTC":
        if tz_offset_minutes is not None:
            offset_label = f"UTC{tz_offset_minutes:+d}m" if tz_offset_minutes != 0 else "UTC"
            return timezone(timedelta(minutes=int(tz_offset_minutes))), offset_label
        return timezone.utc, "UTC"

    try:
        return ZoneInfo(raw_tz), raw_tz
    except ZoneInfoNotFoundError:
        # On platforms without system tzdata (e.g., Windows without tzdata package),
        # use the explicit browser tz_offset_minutes if supplied.
        if tz_offset_minutes is not None:
            return timezone(timedelta(minutes=int(tz_offset_minutes))), raw_tz
        raise ValueError(f"Unsupported or unknown timezone '{raw_tz}'.")


def _parse_utc_timestamp(raw_ts: str):
    """Parse an ISO-8601 or SQLite CURRENT_TIMESTAMP string into a UTC-aware datetime."""
    from datetime import datetime, timezone

    cleaned = (raw_ts or "").strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _streak_motivational_message(current_streak: int, completed_today: bool) -> str:
    if current_streak == 0:
        return "Start your learning streak today — complete a lesson or quiz to light the flame!"
    if not completed_today:
        return f"Keep your {current_streak}-day streak alive! Complete one learning activity today."
    if current_streak == 1:
        return "Great start! You completed today's learning goal — come back tomorrow to build momentum."
    if current_streak < 7:
        return f"{current_streak} days strong! Consistent daily practice locks in long-term mastery."
    return f"Unstoppable {current_streak}-day streak! Your daily discipline is paying off."


def get_student_learning_streak(
    student_id: str,
    timezone_name: Optional[str] = "UTC",
    tz_offset_minutes: Optional[int] = None,
    now_utc: Optional[Any] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Compute persistent, timezone-aware consecutive and longest learning streaks."""
    from datetime import datetime, timedelta, timezone

    if tz_offset_minutes is not None and not (-720 <= int(tz_offset_minutes) <= 840):
        raise ValueError("tz_offset_minutes must be between -720 and 840.")

    tzinfo, tz_label = _resolve_streak_timezone(
        timezone_name=timezone_name,
        tz_offset_minutes=tz_offset_minutes,
    )

    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    today_local = ref_utc.astimezone(tzinfo).date()

    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        event_rows = conn.execute(
            """
            SELECT created_at AS ts
            FROM engagement_events
            WHERE student_id = ?
              AND event_type IN ('content_started', 'content_completed', 'quiz_attempted');
            """,
            (sid,),
        ).fetchall()
        assessment_rows = conn.execute(
            """
            SELECT submitted_at AS ts
            FROM assessments
            WHERE student_id = ?;
            """,
            (sid,),
        ).fetchall()
        progress_rows = conn.execute(
            """
            SELECT COALESCE(last_accessed_at, updated_at) AS ts
            FROM learning_progress
            WHERE student_id = ?
              AND status IN ('in_progress', 'completed');
            """,
            (sid,),
        ).fetchall()

    active_dates = set()
    for row in (*event_rows, *assessment_rows, *progress_rows):
        parsed = _parse_utc_timestamp(str(row["ts"] or ""))
        if parsed is not None:
            active_dates.add(parsed.astimezone(tzinfo).date())

    completed_today = today_local in active_dates
    yesterday_local = today_local - timedelta(days=1)

    current_streak = 0
    cursor_day = today_local if completed_today else (yesterday_local if yesterday_local in active_dates else None)
    while cursor_day is not None and cursor_day in active_dates:
        current_streak += 1
        cursor_day = cursor_day - timedelta(days=1)

    longest_streak = 0
    run_len = 0
    prev_day = None
    for day in sorted(active_dates):
        if prev_day is not None and (day - prev_day).days == 1:
            run_len += 1
        else:
            run_len = 1
        if run_len > longest_streak:
            longest_streak = run_len
        prev_day = day

    last_7_days = []
    for offset in range(6, -1, -1):
        day = today_local - timedelta(days=offset)
        last_7_days.append(
            {
                "date": day.isoformat(),
                "day_label": day.strftime("%a"),
                "active": day in active_dates,
                "is_today": day == today_local,
            }
        )

    active_days_last_7 = sum(1 for item in last_7_days if item["active"])

    return {
        "student_id": sid,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "completed_today": completed_today,
        "active_days_last_7": active_days_last_7,
        "total_active_days": len(active_dates),
        "timezone": tz_label,
        "qualifying_activities": [
            "lesson_started",
            "lesson_progress_or_completed",
            "assessment_submitted",
        ],
        "last_7_days": last_7_days,
        "motivational_message": _streak_motivational_message(current_streak, completed_today),
    }


def get_student_performance_db(
    student_id: str, db_path: Optional[Union[str, Path]] = None
) -> List[Dict[str, Any]]:
    """Return topic performance rows for a student ordered by topic_id."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT student_id, topic_id, assessment_score, mastery_level,
                   questions_attempted, questions_correct
            FROM student_topic_performance
            WHERE student_id = ?
            ORDER BY topic_id ASC;
            """,
            (student_id.strip(),),
        ).fetchall()
    return [dict(r) for r in rows]


def list_student_progress(
    student_id: str,
    db_path: Optional[Union[str, Path]] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total matching count and paginated learning progress for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        clauses: List[str] = ["lp.student_id = ?"]
        params: List[Any] = [sid]
        if status and status.strip():
            clauses.append("lp.status = ?")
            params.append(status.strip())
        where_sql = f"WHERE {' AND '.join(clauses)}"

        total = int(
            conn.execute(
                f"SELECT COUNT(*) AS cnt FROM learning_progress lp {where_sql};",
                params,
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"""
            SELECT lp.progress_id, lp.student_id, lp.content_id, lc.title AS content_title,
                   lp.topic_id, t.topic_name, lp.status, lp.progress_percent,
                   lp.time_spent_minutes, lp.last_accessed_at, lp.updated_at, lp.completed_at
            FROM learning_progress lp
            JOIN learning_content lc ON lc.content_id = lp.content_id
            JOIN topics t ON t.topic_id = lp.topic_id
            {where_sql}
            ORDER BY lp.updated_at DESC, lp.progress_id DESC
            LIMIT ? OFFSET ?;
            """,
            [*params, limit, offset],
        ).fetchall()

    return total, [_row_to_progress_dict(r) for r in rows]


def _fetch_progress_row(conn: sqlite3.Connection, student_id: str, content_id: str) -> sqlite3.Row:
    row = conn.execute(
        """
        SELECT lp.progress_id, lp.student_id, lp.content_id, lc.title AS content_title,
               lp.topic_id, t.topic_name, lp.status, lp.progress_percent,
               lp.time_spent_minutes, lp.last_accessed_at, lp.updated_at, lp.completed_at
        FROM learning_progress lp
        JOIN learning_content lc ON lc.content_id = lp.content_id
        JOIN topics t ON t.topic_id = lp.topic_id
        WHERE lp.student_id = ? AND lp.content_id = ?;
        """,
        (student_id, content_id),
    ).fetchone()
    assert row is not None
    return row


def upsert_student_progress(
    student_id: str,
    content_id: str,
    status: str,
    progress_percent: float,
    time_spent_minutes: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create or update learning progress for a (student_id, content_id) pair transactionally."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cid, tid = _get_content_topic_id(conn, content_id)
        now_iso = _utc_now_iso()
        completed_at = now_iso if status == "completed" else None

        conn.execute(
            """
            INSERT INTO learning_progress (
                student_id, content_id, topic_id, status, progress_percent,
                time_spent_minutes, last_accessed_at, updated_at, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id, content_id) DO UPDATE SET
                topic_id = excluded.topic_id,
                status = excluded.status,
                progress_percent = excluded.progress_percent,
                time_spent_minutes = excluded.time_spent_minutes,
                last_accessed_at = excluded.last_accessed_at,
                updated_at = excluded.updated_at,
                completed_at = CASE
                    WHEN excluded.status = 'completed' THEN COALESCE(learning_progress.completed_at, excluded.completed_at)
                    ELSE NULL
                END;
            """,
            (sid, cid, tid, status, float(progress_percent), int(time_spent_minutes), now_iso, now_iso, completed_at),
        )
        row = _fetch_progress_row(conn, sid, cid)
    return _row_to_progress_dict(row)


def patch_student_progress(
    student_id: str,
    content_id: str,
    status: Optional[str] = None,
    progress_percent: Optional[float] = None,
    time_spent_minutes: Optional[int] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Partially update existing learning progress without overwriting unspecified fields."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cid, _ = _get_content_topic_id(conn, content_id)

        existing = conn.execute(
            """
            SELECT status, progress_percent, time_spent_minutes, completed_at
            FROM learning_progress
            WHERE student_id = ? AND content_id = ?;
            """,
            (sid, cid),
        ).fetchone()
        if not existing:
            raise ProgressNotFoundDBError(
                f"Progress record for student '{sid}' and content '{cid}' not found."
            )

        new_status = status if status is not None else str(existing["status"])
        new_percent = (
            float(progress_percent) if progress_percent is not None else float(existing["progress_percent"])
        )
        new_time = (
            int(time_spent_minutes) if time_spent_minutes is not None else int(existing["time_spent_minutes"])
        )
        now_iso = _utc_now_iso()

        if new_status == "completed":
            new_completed_at = existing["completed_at"] or now_iso
        elif status is not None and status != "completed":
            new_completed_at = None
        else:
            new_completed_at = existing["completed_at"]

        conn.execute(
            """
            UPDATE learning_progress
            SET status = ?,
                progress_percent = ?,
                time_spent_minutes = ?,
                last_accessed_at = ?,
                updated_at = ?,
                completed_at = ?
            WHERE student_id = ? AND content_id = ?;
            """,
            (new_status, new_percent, new_time, now_iso, now_iso, new_completed_at, sid, cid),
        )
        row = _fetch_progress_row(conn, sid, cid)
    return _row_to_progress_dict(row)


def create_engagement_event(
    student_id: str,
    event_type: str,
    content_id: Optional[str] = None,
    duration_seconds: int = 0,
    metadata: Optional[Dict[str, Any]] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Append an engagement event record transactionally."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cid: Optional[str] = None
        tid: Optional[str] = None
        if content_id is not None and content_id.strip():
            cid, tid = _get_content_topic_id(conn, content_id)

        now_iso = _utc_now_iso()
        metadata_json = json.dumps(metadata or {}, separators=(",", ":"), sort_keys=True)

        cursor = conn.execute(
            """
            INSERT INTO engagement_events (
                student_id, content_id, topic_id, event_type,
                duration_seconds, metadata_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (sid, cid, tid, event_type, int(duration_seconds), metadata_json, now_iso),
        )
        row = conn.execute(
            """
            SELECT event_id, student_id, content_id, topic_id, event_type,
                   duration_seconds, metadata_json, created_at
            FROM engagement_events
            WHERE event_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert row is not None
    return _row_to_event_dict(row)


def list_engagement_events(
    student_id: str,
    db_path: Optional[Union[str, Path]] = None,
    event_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total matching count and paginated append-only engagement events for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        clauses: List[str] = ["student_id = ?"]
        params: List[Any] = [sid]
        if event_type and event_type.strip():
            clauses.append("event_type = ?")
            params.append(event_type.strip())
        where_sql = f"WHERE {' AND '.join(clauses)}"

        total = int(
            conn.execute(
                f"SELECT COUNT(*) AS cnt FROM engagement_events {where_sql};",
                params,
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"""
            SELECT event_id, student_id, content_id, topic_id, event_type,
                   duration_seconds, metadata_json, created_at
            FROM engagement_events
            {where_sql}
            ORDER BY created_at DESC, event_id DESC
            LIMIT ? OFFSET ?;
            """,
            [*params, limit, offset],
        ).fetchall()

    return total, [_row_to_event_dict(r) for r in rows]


def _ensure_topic_exists(conn: sqlite3.Connection, topic_id: str) -> Tuple[str, str]:
    tid = topic_id.strip()
    row = conn.execute(
        "SELECT topic_id, topic_name FROM topics WHERE topic_id = ?;",
        (tid,),
    ).fetchone()
    if not row:
        raise TopicNotFoundDBError(f"Topic '{tid}' not found.")
    return str(row["topic_id"]), str(row["topic_name"])


def _row_to_assessment_dict(r: sqlite3.Row, duplicate: bool = False) -> Dict[str, Any]:
    return {
        "assessment_id": int(r["assessment_id"]),
        "student_id": r["student_id"],
        "topic_id": r["topic_id"],
        "topic_name": r["topic_name"],
        "content_id": r["content_id"],
        "questions_attempted": int(r["questions_attempted"]),
        "questions_correct": int(r["questions_correct"]),
        "assessment_score": float(r["assessment_score"]),
        "previous_mastery_score": (
            float(r["previous_mastery_score"]) if r["previous_mastery_score"] is not None else None
        ),
        "updated_mastery_score": float(r["updated_mastery_score"]),
        "previous_mastery_level": r["previous_mastery_level"],
        "updated_mastery_level": r["updated_mastery_level"],
        "idempotency_key": r["idempotency_key"],
        "submitted_at": r["submitted_at"],
        "duplicate": duplicate,
    }


def submit_student_assessment(
    student_id: str,
    topic_id: str,
    questions_attempted: int,
    questions_correct: int,
    content_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist an assessment, update topic mastery + overall score, and log engagement transactionally.

    Mastery Update Rule (deterministic EWMA):
    - submission_score = round((questions_correct / questions_attempted) * 100.0, 1)
    - If prior topic mastery exists: updated_score = round(0.40 * prior + 0.60 * submission_score, 1)
    - Otherwise: updated_score = submission_score
    - Level: >=80.0 mastery, >=60.0 developing, <60.0 weakness
    """
    if questions_attempted < 1:
        raise ValueError("questions_attempted must be at least 1.")
    if questions_correct < 0 or questions_correct > questions_attempted:
        raise ValueError("questions_correct must be between 0 and questions_attempted.")

    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None

    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        tid, _topic_name = _ensure_topic_exists(conn, topic_id)
        cid: Optional[str] = None
        if content_id is not None and content_id.strip():
            cid, _ = _get_content_topic_id(conn, content_id)

        if clean_key is not None:
            existing_idem = conn.execute(
                """
                SELECT a.assessment_id, a.student_id, a.topic_id, t.topic_name, a.content_id,
                       a.questions_attempted, a.questions_correct, a.assessment_score,
                       a.previous_mastery_score, a.updated_mastery_score,
                       a.previous_mastery_level, a.updated_mastery_level,
                       a.idempotency_key, a.submitted_at
                FROM assessments a
                JOIN topics t ON t.topic_id = a.topic_id
                WHERE a.student_id = ? AND a.idempotency_key = ?;
                """,
                (sid, clean_key),
            ).fetchone()
            if existing_idem:
                return _row_to_assessment_dict(existing_idem, duplicate=True)

        submission_score = round((questions_correct / questions_attempted) * 100.0, 1)
        perf_row = conn.execute(
            """
            SELECT assessment_score, mastery_level, questions_attempted, questions_correct
            FROM student_topic_performance
            WHERE student_id = ? AND topic_id = ?;
            """,
            (sid, tid),
        ).fetchone()

        if perf_row:
            prev_score: Optional[float] = float(perf_row["assessment_score"])
            prev_level: Optional[str] = str(perf_row["mastery_level"])
            updated_score = round((0.40 * prev_score) + (0.60 * submission_score), 1)
            total_attempted = int(perf_row["questions_attempted"]) + questions_attempted
            total_correct = int(perf_row["questions_correct"]) + questions_correct
        else:
            prev_score = None
            prev_level = None
            updated_score = submission_score
            total_attempted = questions_attempted
            total_correct = questions_correct

        updated_level = classify_mastery_level(updated_score)
        now_iso = _utc_now_iso()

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
            (sid, tid, updated_score, updated_level, total_attempted, total_correct),
        )

        avg_row = conn.execute(
            "SELECT ROUND(AVG(assessment_score), 1) AS avg_score FROM student_topic_performance WHERE student_id = ?;",
            (sid,),
        ).fetchone()
        if avg_row and avg_row["avg_score"] is not None:
            conn.execute(
                "UPDATE students SET overall_score = ? WHERE student_id = ?;",
                (float(avg_row["avg_score"]), sid),
            )

        cursor = conn.execute(
            """
            INSERT INTO assessments (
                student_id, topic_id, content_id, questions_attempted, questions_correct,
                assessment_score, previous_mastery_score, updated_mastery_score,
                previous_mastery_level, updated_mastery_level, idempotency_key, submitted_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                sid,
                tid,
                cid,
                int(questions_attempted),
                int(questions_correct),
                submission_score,
                prev_score,
                updated_score,
                prev_level,
                updated_level,
                clean_key,
                now_iso,
            ),
        )

        meta_json = json.dumps(
            {
                "assessment_id": cursor.lastrowid,
                "topic_id": tid,
                "submission_score": submission_score,
                "updated_mastery_score": updated_score,
                "updated_mastery_level": updated_level,
            },
            separators=(",", ":"),
            sort_keys=True,
        )
        conn.execute(
            """
            INSERT INTO engagement_events (
                student_id, content_id, topic_id, event_type,
                duration_seconds, metadata_json, created_at
            )
            VALUES (?, ?, ?, 'quiz_attempted', 0, ?, ?);
            """,
            (sid, cid, tid, meta_json, now_iso),
        )

        saved = conn.execute(
            """
            SELECT a.assessment_id, a.student_id, a.topic_id, t.topic_name, a.content_id,
                   a.questions_attempted, a.questions_correct, a.assessment_score,
                   a.previous_mastery_score, a.updated_mastery_score,
                   a.previous_mastery_level, a.updated_mastery_level,
                   a.idempotency_key, a.submitted_at
            FROM assessments a
            JOIN topics t ON t.topic_id = a.topic_id
            WHERE a.assessment_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert saved is not None
    return _row_to_assessment_dict(saved, duplicate=False)


def list_student_assessments(
    student_id: str,
    db_path: Optional[Union[str, Path]] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return total count and paginated assessment history for a student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        total = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM assessments WHERE student_id = ?;",
                (sid,),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            """
            SELECT a.assessment_id, a.student_id, a.topic_id, t.topic_name, a.content_id,
                   a.questions_attempted, a.questions_correct, a.assessment_score,
                   a.previous_mastery_score, a.updated_mastery_score,
                   a.previous_mastery_level, a.updated_mastery_level,
                   a.idempotency_key, a.submitted_at
            FROM assessments a
            JOIN topics t ON t.topic_id = a.topic_id
            WHERE a.student_id = ?
            ORDER BY a.submitted_at DESC, a.assessment_id DESC
            LIMIT ? OFFSET ?;
            """,
            (sid, limit, offset),
        ).fetchall()

    return total, [_row_to_assessment_dict(r, duplicate=False) for r in rows]


def list_topic_questions(
    topic_id: str,
    limit: int = 20,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Return topic name and questions WITHOUT correct_option or explanation."""
    with db_session(db_path) as conn:
        tid, topic_name = _ensure_topic_exists(conn, topic_id)
        rows = conn.execute(
            """
            SELECT question_id, topic_id, question_text,
                   option_a, option_b, option_c, option_d,
                   difficulty, synthetic, source_note
            FROM questions
            WHERE topic_id = ?
            ORDER BY question_id ASC
            LIMIT ?;
            """,
            (tid, limit),
        ).fetchall()

    items: List[Dict[str, Any]] = []
    for r in rows:
        items.append(
            {
                "question_id": str(r["question_id"]),
                "topic_id": str(r["topic_id"]),
                "question_text": str(r["question_text"]),
                "options": {
                    "A": str(r["option_a"]),
                    "B": str(r["option_b"]),
                    "C": str(r["option_c"]),
                    "D": str(r["option_d"]),
                },
                "difficulty": str(r["difficulty"]),
                "synthetic": bool(int(r["synthetic"])),
                "source_note": str(r["source_note"]),
            }
        )
    return topic_name, items


def grade_and_submit_student_assessment(
    student_id: str,
    topic_id: str,
    answers: List[Dict[str, str]],
    content_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Validate answers against the SQLite question bank, grade server-side, and persist mastery."""
    if not answers:
        raise ValueError("At least one question answer must be submitted.")

    seen_qids: set[str] = set()
    normalized_answers: List[Tuple[str, str]] = []
    for item in answers:
        qid = str(item.get("question_id") or "").strip()
        selected = str(item.get("selected_option") or "").strip().upper()
        if not qid:
            raise ValueError("Each answer must include a non-empty question_id.")
        if qid in seen_qids:
            raise ValueError(f"Duplicate answer submitted for question '{qid}'.")
        if selected not in {"A", "B", "C", "D"}:
            raise ValueError(f"Invalid selected_option '{selected}' for question '{qid}'.")
        seen_qids.add(qid)
        normalized_answers.append((qid, selected))

    with db_session(db_path) as conn:
        _ensure_student_exists(conn, student_id)
        tid, _topic_name = _ensure_topic_exists(conn, topic_id)
        placeholders = ",".join("?" for _ in normalized_answers)
        q_rows = conn.execute(
            f"""
            SELECT question_id, topic_id, question_text, correct_option, explanation
            FROM questions
            WHERE question_id IN ({placeholders});
            """,
            tuple(qid for qid, _ in normalized_answers),
        ).fetchall()

    q_map = {str(r["question_id"]): r for r in q_rows}
    missing_qids = [qid for qid, _ in normalized_answers if qid not in q_map]
    if missing_qids:
        raise ValueError(f"Invalid question_id(s): {', '.join(missing_qids)}.")

    question_results: List[Dict[str, Any]] = []
    correct_count = 0
    for qid, selected in normalized_answers:
        q_row = q_map[qid]
        if str(q_row["topic_id"]) != tid:
            raise ValueError(
                f"Question '{qid}' belongs to topic '{q_row['topic_id']}', not '{tid}'."
            )
        correct_opt = str(q_row["correct_option"]).strip().upper()
        is_correct = selected == correct_opt
        if is_correct:
            correct_count += 1
        question_results.append(
            {
                "question_id": qid,
                "question_text": str(q_row["question_text"]),
                "selected_option": selected,
                "correct_option": correct_opt,
                "is_correct": is_correct,
                "explanation": str(q_row["explanation"]),
            }
        )

    record = submit_student_assessment(
        student_id=student_id,
        topic_id=tid,
        questions_attempted=len(normalized_answers),
        questions_correct=correct_count,
        content_id=content_id,
        idempotency_key=idempotency_key,
        db_path=db_path,
    )
    record["question_results"] = question_results
    return record


def get_pre_delivery_by_idempotency_key(
    idempotency_key: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Return a previously stored pre-delivery verification record by idempotency_key."""
    clean_key = (idempotency_key or "").strip()
    if not clean_key:
        return None
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT verification_id, request_id, idempotency_key, source_system, content_key,
                   version, parent_request_id, reliability_score, verdict, release_decision,
                   released, regeneration_requested, policy_json, result_json, created_at
            FROM pre_delivery_verifications
            WHERE idempotency_key = ?;
            """,
            (clean_key,),
        ).fetchone()
    if not row:
        return None
    payload = json.loads(str(row["result_json"]))
    payload["duplicate"] = True
    return payload


def record_pre_delivery_verification(
    *,
    request_id: str,
    idempotency_key: Optional[str],
    source_system: str,
    content_key: str,
    parent_request_id: Optional[str],
    response_text: str,
    reliability_score: float,
    verdict: str,
    release_decision: str,
    released: bool,
    regeneration_requested: bool,
    policy_dict: Dict[str, Any],
    result_payload: Dict[str, Any],
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist a pre-delivery verification audit record with monotonic version tracking."""
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    now_iso = _utc_now_iso()

    with db_session(db_path) as conn:
        ver_row = conn.execute(
            """
            SELECT COALESCE(MAX(version), 0) AS max_ver
            FROM pre_delivery_verifications
            WHERE source_system = ? AND content_key = ?;
            """,
            (source_system.strip(), content_key.strip()),
        ).fetchone()
        next_version = int(ver_row["max_ver"]) + 1 if ver_row else 1

        stored_payload = dict(result_payload)
        stored_payload["request_id"] = request_id
        stored_payload["idempotency_key"] = clean_key
        stored_payload["source_system"] = source_system.strip()
        stored_payload["content_key"] = content_key.strip()
        stored_payload["version"] = next_version
        stored_payload["parent_request_id"] = parent_request_id
        stored_payload["created_at"] = now_iso
        stored_payload["duplicate"] = False

        conn.execute(
            """
            INSERT INTO pre_delivery_verifications (
                request_id, idempotency_key, source_system, content_key, version,
                parent_request_id, response_text, reliability_score, verdict,
                release_decision, released, regeneration_requested,
                policy_json, result_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                request_id,
                clean_key,
                source_system.strip(),
                content_key.strip(),
                next_version,
                parent_request_id,
                response_text,
                float(reliability_score),
                verdict,
                release_decision,
                1 if released else 0,
                1 if regeneration_requested else 0,
                json.dumps(policy_dict, separators=(",", ":"), sort_keys=True),
                json.dumps(stored_payload, separators=(",", ":"), sort_keys=True),
                now_iso,
            ),
        )
    return stored_payload


def list_pre_delivery_history(
    *,
    source_system: Optional[str] = None,
    content_key: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return paginated audit history of pre-delivery verification records."""
    clauses: List[str] = []
    params: List[Any] = []
    if source_system and source_system.strip():
        clauses.append("source_system = ?")
        params.append(source_system.strip())
    if content_key and content_key.strip():
        clauses.append("content_key = ?")
        params.append(content_key.strip())
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session(db_path) as conn:
        total = int(
            conn.execute(
                f"SELECT COUNT(*) AS cnt FROM pre_delivery_verifications {where_sql};",
                tuple(params),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            f"""
            SELECT request_id, idempotency_key, source_system, content_key, version,
                   parent_request_id, reliability_score, verdict, release_decision,
                   released, regeneration_requested, created_at
            FROM pre_delivery_verifications
            {where_sql}
            ORDER BY version DESC, verification_id DESC
            LIMIT ? OFFSET ?;
            """,
            tuple(params + [limit, offset]),
        ).fetchall()

    items = [
        {
            "request_id": str(r["request_id"]),
            "idempotency_key": str(r["idempotency_key"]) if r["idempotency_key"] is not None else None,
            "source_system": str(r["source_system"]),
            "content_key": str(r["content_key"]),
            "version": int(r["version"]),
            "parent_request_id": str(r["parent_request_id"]) if r["parent_request_id"] is not None else None,
            "reliability_score": float(r["reliability_score"]),
            "verdict": str(r["verdict"]),
            "release_decision": str(r["release_decision"]),
            "released": bool(int(r["released"])),
            "regeneration_requested": bool(int(r["regeneration_requested"])),
            "created_at": str(r["created_at"]),
        }
        for r in rows
    ]
    return total, items


def append_tutor_message(
    *,
    student_id: str,
    role: str,
    message_text: str,
    topic_id: Optional[str] = None,
    intent: str = "explanation",
    verification_request_id: Optional[str] = None,
    release_decision: Optional[str] = None,
    released: bool = True,
    verification_report: Optional[Dict[str, Any]] = None,
    sources: Optional[List[Dict[str, Any]]] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Persist a student or verified tutor message in SQLite with student ownership."""
    now_iso = _utc_now_iso()
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        tid: Optional[str] = None
        if topic_id and topic_id.strip():
            tid, _ = _ensure_topic_exists(conn, topic_id)
        v_json = (
            json.dumps(verification_report, separators=(",", ":"), sort_keys=True)
            if verification_report is not None
            else None
        )
        s_json = json.dumps(sources or [], separators=(",", ":"), sort_keys=True)
        cursor = conn.execute(
            """
            INSERT INTO tutor_messages (
                student_id, role, message_text, topic_id, intent,
                verification_request_id, release_decision, released,
                verification_json, sources_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                sid,
                role,
                message_text,
                tid,
                intent,
                verification_request_id,
                release_decision,
                1 if released else 0,
                v_json,
                s_json,
                now_iso,
            ),
        )
        row = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE message_id = ?;
            """,
            (cursor.lastrowid,),
        ).fetchone()
    assert row is not None
    return {
        "message_id": int(row["message_id"]),
        "student_id": str(row["student_id"]),
        "role": str(row["role"]),
        "message_text": str(row["message_text"]),
        "topic_id": str(row["topic_id"]) if row["topic_id"] is not None else None,
        "intent": str(row["intent"]),
        "verification_request_id": (
            str(row["verification_request_id"])
            if row["verification_request_id"] is not None
            else None
        ),
        "release_decision": (
            str(row["release_decision"]) if row["release_decision"] is not None else None
        ),
        "released": bool(int(row["released"])),
        "verification_report": (
            json.loads(str(row["verification_json"])) if row["verification_json"] else None
        ),
        "sources": json.loads(str(row["sources_json"] or "[]")),
        "created_at": str(row["created_at"]),
    }


def list_tutor_messages(
    student_id: str,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Return paginated tutor conversation history owned by student_id."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        total = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM tutor_messages WHERE student_id = ?;",
                (sid,),
            ).fetchone()["cnt"]
        )
        rows = conn.execute(
            """
            SELECT message_id, student_id, role, message_text, topic_id, intent,
                   verification_request_id, release_decision, released,
                   verification_json, sources_json, created_at
            FROM tutor_messages
            WHERE student_id = ?
            ORDER BY message_id ASC
            LIMIT ? OFFSET ?;
            """,
            (sid, limit, offset),
        ).fetchall()

    items = [
        {
            "message_id": int(r["message_id"]),
            "student_id": str(r["student_id"]),
            "role": str(r["role"]),
            "message_text": str(r["message_text"]),
            "topic_id": str(r["topic_id"]) if r["topic_id"] is not None else None,
            "intent": str(r["intent"]),
            "verification_request_id": (
                str(r["verification_request_id"])
                if r["verification_request_id"] is not None
                else None
            ),
            "release_decision": (
                str(r["release_decision"]) if r["release_decision"] is not None else None
            ),
            "released": bool(int(r["released"])),
            "verification_report": (
                json.loads(str(r["verification_json"])) if r["verification_json"] else None
            ),
            "sources": json.loads(str(r["sources_json"] or "[]")),
            "created_at": str(r["created_at"]),
        }
        for r in rows
    ]
    return total, items


def clear_tutor_messages(student_id: str, db_path: Optional[Union[str, Path]] = None) -> int:
    """Delete tutor conversation history for a single student."""
    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        cursor = conn.execute("DELETE FROM tutor_messages WHERE student_id = ?;", (sid,))
        return int(cursor.rowcount)


QUALIFYING_STREAK_EVENT_TYPES = ("content_started", "content_completed", "quiz_attempted")


def _resolve_streak_timezone(
    timezone_name: Optional[str] = None,
    tz_offset_minutes: Optional[int] = None,
):
    """Resolve a tzinfo from IANA timezone name or explicit UTC offset minutes."""
    from datetime import timedelta, timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    raw_tz = (timezone_name or "UTC").strip() or "UTC"
    if raw_tz.upper() == "UTC":
        if tz_offset_minutes is not None:
            offset_label = f"UTC{tz_offset_minutes:+d}m" if tz_offset_minutes != 0 else "UTC"
            return timezone(timedelta(minutes=int(tz_offset_minutes))), offset_label
        return timezone.utc, "UTC"

    try:
        return ZoneInfo(raw_tz), raw_tz
    except ZoneInfoNotFoundError:
        # On platforms without system tzdata (e.g., Windows without tzdata package),
        # use the explicit browser tz_offset_minutes if supplied.
        if tz_offset_minutes is not None:
            return timezone(timedelta(minutes=int(tz_offset_minutes))), raw_tz
        raise ValueError(f"Unsupported or unknown timezone '{raw_tz}'.")


def _parse_utc_timestamp(raw_ts: str):
    """Parse an ISO-8601 or SQLite CURRENT_TIMESTAMP string into a UTC-aware datetime."""
    from datetime import datetime, timezone

    cleaned = (raw_ts or "").strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _streak_motivational_message(current_streak: int, completed_today: bool) -> str:
    if current_streak == 0:
        return "Start your learning streak today — complete a lesson or quiz to light the flame!"
    if not completed_today:
        return f"Keep your {current_streak}-day streak alive! Complete one learning activity today."
    if current_streak == 1:
        return "Great start! You completed today's learning goal — come back tomorrow to build momentum."
    if current_streak < 7:
        return f"{current_streak} days strong! Consistent daily practice locks in long-term mastery."
    return f"Unstoppable {current_streak}-day streak! Your daily discipline is paying off."


def get_student_learning_streak(
    student_id: str,
    timezone_name: Optional[str] = "UTC",
    tz_offset_minutes: Optional[int] = None,
    now_utc: Optional[Any] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Compute persistent, timezone-aware consecutive and longest learning streaks."""
    from datetime import datetime, timedelta, timezone

    if tz_offset_minutes is not None and not (-720 <= int(tz_offset_minutes) <= 840):
        raise ValueError("tz_offset_minutes must be between -720 and 840.")

    tzinfo, tz_label = _resolve_streak_timezone(
        timezone_name=timezone_name,
        tz_offset_minutes=tz_offset_minutes,
    )

    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    today_local = ref_utc.astimezone(tzinfo).date()

    with db_session(db_path) as conn:
        sid = _ensure_student_exists(conn, student_id)
        event_rows = conn.execute(
            """
            SELECT created_at AS ts
            FROM engagement_events
            WHERE student_id = ?
              AND event_type IN ('content_started', 'content_completed', 'quiz_attempted');
            """,
            (sid,),
        ).fetchall()
        assessment_rows = conn.execute(
            """
            SELECT submitted_at AS ts
            FROM assessments
            WHERE student_id = ?;
            """,
            (sid,),
        ).fetchall()
        progress_rows = conn.execute(
            """
            SELECT COALESCE(last_accessed_at, updated_at) AS ts
            FROM learning_progress
            WHERE student_id = ?
              AND status IN ('in_progress', 'completed');
            """,
            (sid,),
        ).fetchall()

    active_dates = set()
    for row in (*event_rows, *assessment_rows, *progress_rows):
        parsed = _parse_utc_timestamp(str(row["ts"] or ""))
        if parsed is not None:
            active_dates.add(parsed.astimezone(tzinfo).date())

    completed_today = today_local in active_dates
    yesterday_local = today_local - timedelta(days=1)

    current_streak = 0
    cursor_day = today_local if completed_today else (yesterday_local if yesterday_local in active_dates else None)
    while cursor_day is not None and cursor_day in active_dates:
        current_streak += 1
        cursor_day = cursor_day - timedelta(days=1)

    longest_streak = 0
    run_len = 0
    prev_day = None
    for day in sorted(active_dates):
        if prev_day is not None and (day - prev_day).days == 1:
            run_len += 1
        else:
            run_len = 1
        if run_len > longest_streak:
            longest_streak = run_len
        prev_day = day

    last_7_days = []
    for offset in range(6, -1, -1):
        day = today_local - timedelta(days=offset)
        last_7_days.append(
            {
                "date": day.isoformat(),
                "day_label": day.strftime("%a"),
                "active": day in active_dates,
                "is_today": day == today_local,
            }
        )

    active_days_last_7 = sum(1 for item in last_7_days if item["active"])

    return {
        "student_id": sid,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "completed_today": completed_today,
        "active_days_last_7": active_days_last_7,
        "total_active_days": len(active_dates),
        "timezone": tz_label,
        "qualifying_activities": [
            "lesson_started",
            "lesson_progress_or_completed",
            "assessment_submitted",
        ],
        "last_7_days": last_7_days,
        "motivational_message": _streak_motivational_message(current_streak, completed_today),
    }

"""Versioned, repeatable SQLite schema initialization and migrations."""

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import secrets
from typing import Dict, List, Optional, Tuple, Union

from backend.db.config import SCHEMA_VERSION, get_revision_retention_days
from backend.db.connection import db_session

SCHEMA_MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);
"""

V1_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS students (
        student_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        course TEXT NOT NULL,
        semester INTEGER NOT NULL CHECK (semester >= 1),
        overall_score REAL NOT NULL CHECK (overall_score >= 0.0 AND overall_score <= 100.0),
        learning_preference TEXT NOT NULL,
        time_available_minutes INTEGER NOT NULL CHECK (time_available_minutes >= 0),
        programming_experience TEXT NOT NULL,
        synthetic INTEGER NOT NULL DEFAULT 1 CHECK (synthetic IN (0, 1)),
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS topics (
        topic_id TEXT PRIMARY KEY,
        topic_name TEXT NOT NULL,
        subject TEXT NOT NULL,
        description TEXT NOT NULL,
        difficulty TEXT NOT NULL,
        prerequisite_topic_ids TEXT NOT NULL DEFAULT ''
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS learning_content (
        content_id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        topic_id TEXT NOT NULL,
        content_type TEXT NOT NULL,
        difficulty TEXT NOT NULL,
        estimated_minutes INTEGER NOT NULL CHECK (estimated_minutes >= 0),
        description TEXT NOT NULL,
        learning_objective TEXT NOT NULL,
        source_type TEXT NOT NULL,
        source_name TEXT NOT NULL,
        source_url TEXT NOT NULL,
        synthetic INTEGER NOT NULL DEFAULT 0 CHECK (synthetic IN (0, 1)),
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE RESTRICT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS student_topic_performance (
        student_id TEXT NOT NULL,
        topic_id TEXT NOT NULL,
        assessment_score REAL NOT NULL CHECK (assessment_score >= 0.0 AND assessment_score <= 100.0),
        mastery_level TEXT NOT NULL,
        questions_attempted INTEGER NOT NULL CHECK (questions_attempted >= 0),
        questions_correct INTEGER NOT NULL CHECK (questions_correct >= 0),
        PRIMARY KEY (student_id, topic_id),
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE RESTRICT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS learning_progress (
        progress_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        content_id TEXT NOT NULL,
        topic_id TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'not_started'
            CHECK (status IN ('not_started', 'in_progress', 'completed')),
        progress_percent REAL NOT NULL DEFAULT 0.0
            CHECK (progress_percent >= 0.0 AND progress_percent <= 100.0),
        time_spent_minutes INTEGER NOT NULL DEFAULT 0 CHECK (time_spent_minutes >= 0),
        last_accessed_at TEXT,
        updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        UNIQUE (student_id, content_id),
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        FOREIGN KEY (content_id) REFERENCES learning_content(content_id) ON DELETE CASCADE,
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE RESTRICT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS engagement_events (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        content_id TEXT,
        topic_id TEXT,
        event_type TEXT NOT NULL,
        duration_seconds INTEGER NOT NULL DEFAULT 0 CHECK (duration_seconds >= 0),
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        FOREIGN KEY (content_id) REFERENCES learning_content(content_id) ON DELETE SET NULL,
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE SET NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_students_course ON students(course);",
    "CREATE INDEX IF NOT EXISTS idx_students_experience ON students(programming_experience);",
    "CREATE INDEX IF NOT EXISTS idx_topics_subject ON topics(subject);",
    "CREATE INDEX IF NOT EXISTS idx_content_topic_id ON learning_content(topic_id);",
    "CREATE INDEX IF NOT EXISTS idx_content_type ON learning_content(content_type);",
    "CREATE INDEX IF NOT EXISTS idx_content_difficulty ON learning_content(difficulty);",
    "CREATE INDEX IF NOT EXISTS idx_perf_student_id ON student_topic_performance(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_perf_topic_id ON student_topic_performance(topic_id);",
    "CREATE INDEX IF NOT EXISTS idx_perf_mastery_level ON student_topic_performance(mastery_level);",
    "CREATE INDEX IF NOT EXISTS idx_progress_student_id ON learning_progress(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_progress_topic_id ON learning_progress(topic_id);",
    "CREATE INDEX IF NOT EXISTS idx_events_student_id ON engagement_events(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_events_content_id ON engagement_events(content_id);",
    "CREATE INDEX IF NOT EXISTS idx_events_created_at ON engagement_events(created_at);",
]

V2_STATEMENTS: List[str] = [
    "ALTER TABLE learning_progress ADD COLUMN completed_at TEXT;",
    "CREATE INDEX IF NOT EXISTS idx_progress_status ON learning_progress(status);",
    "CREATE INDEX IF NOT EXISTS idx_events_type ON engagement_events(event_type);",
]

V3_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('student', 'admin')),
        student_id TEXT UNIQUE,
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        CHECK (
            (role = 'student' AND student_id IS NOT NULL)
            OR (role = 'admin' AND student_id IS NULL)
        )
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS user_sessions (
        session_id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        csrf_token TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        revoked_at TEXT,
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);",
    "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);",
    "CREATE INDEX IF NOT EXISTS idx_users_student_id ON users(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON user_sessions(user_id);",
    "CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON user_sessions(expires_at);",
]

V4_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS assessments (
        assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        topic_id TEXT NOT NULL,
        content_id TEXT,
        questions_attempted INTEGER NOT NULL CHECK (questions_attempted >= 1),
        questions_correct INTEGER NOT NULL CHECK (questions_correct >= 0 AND questions_correct <= questions_attempted),
        assessment_score REAL NOT NULL CHECK (assessment_score >= 0.0 AND assessment_score <= 100.0),
        previous_mastery_score REAL,
        updated_mastery_score REAL NOT NULL CHECK (updated_mastery_score >= 0.0 AND updated_mastery_score <= 100.0),
        previous_mastery_level TEXT,
        updated_mastery_level TEXT NOT NULL,
        idempotency_key TEXT,
        submitted_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE RESTRICT,
        FOREIGN KEY (content_id) REFERENCES learning_content(content_id) ON DELETE SET NULL,
        UNIQUE (student_id, idempotency_key)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_assessments_student_id ON assessments(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_assessments_topic_id ON assessments(topic_id);",
    "CREATE INDEX IF NOT EXISTS idx_assessments_submitted_at ON assessments(submitted_at);",
]

V5_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS questions (
        question_id TEXT PRIMARY KEY,
        topic_id TEXT NOT NULL,
        question_text TEXT NOT NULL,
        option_a TEXT NOT NULL,
        option_b TEXT NOT NULL,
        option_c TEXT NOT NULL,
        option_d TEXT NOT NULL,
        correct_option TEXT NOT NULL CHECK (correct_option IN ('A', 'B', 'C', 'D')),
        explanation TEXT NOT NULL,
        difficulty TEXT NOT NULL DEFAULT 'medium',
        synthetic INTEGER NOT NULL DEFAULT 0 CHECK (synthetic IN (0, 1)),
        source_note TEXT NOT NULL DEFAULT '',
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE RESTRICT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_questions_topic_id ON questions(topic_id);",
]

V6_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS pre_delivery_verifications (
        verification_id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id TEXT NOT NULL UNIQUE,
        idempotency_key TEXT UNIQUE,
        source_system TEXT NOT NULL,
        content_key TEXT NOT NULL,
        version INTEGER NOT NULL CHECK (version >= 1),
        parent_request_id TEXT,
        response_text TEXT NOT NULL,
        reliability_score REAL NOT NULL,
        verdict TEXT NOT NULL,
        release_decision TEXT NOT NULL CHECK (release_decision IN ('RELEASE', 'REVIEW', 'BLOCK')),
        released INTEGER NOT NULL CHECK (released IN (0, 1)),
        regeneration_requested INTEGER NOT NULL CHECK (regeneration_requested IN (0, 1)),
        policy_json TEXT NOT NULL,
        result_json TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_pre_delivery_content_key ON pre_delivery_verifications(source_system, content_key, version);",
    "CREATE INDEX IF NOT EXISTS idx_pre_delivery_created_at ON pre_delivery_verifications(created_at);",
]

V7_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS tutor_messages (
        message_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('student', 'tutor')),
        message_text TEXT NOT NULL,
        topic_id TEXT,
        intent TEXT NOT NULL DEFAULT 'explanation',
        verification_request_id TEXT,
        release_decision TEXT CHECK (release_decision IN ('RELEASE', 'REVIEW', 'BLOCK')),
        released INTEGER NOT NULL DEFAULT 1 CHECK (released IN (0, 1)),
        verification_json TEXT,
        sources_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE SET NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_tutor_messages_student_id ON tutor_messages(student_id, message_id);",
]

V8_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS verification_revisions (
        revision_id INTEGER PRIMARY KEY AUTOINCREMENT,
        revision_uuid TEXT NOT NULL UNIQUE,
        chain_id TEXT NOT NULL,
        parent_revision_id TEXT,
        original_response_text TEXT NOT NULL,
        revised_response_text TEXT NOT NULL,
        source_context TEXT,
        original_result_json TEXT NOT NULL,
        revised_result_json TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_verification_revisions_chain_id ON verification_revisions(chain_id, revision_id);",
    "CREATE INDEX IF NOT EXISTS idx_verification_revisions_parent_revision_id ON verification_revisions(parent_revision_id);",
]

V9_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS verification_revision_chains (
        chain_id TEXT PRIMARY KEY,
        owner_token_hash TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_verification_revision_chains_expires_at ON verification_revision_chains(expires_at);",
]

V10_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS student_goals (
        goal_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        topic_id TEXT NOT NULL,
        target_score REAL NOT NULL CHECK (target_score >= 0.0 AND target_score <= 100.0),
        status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'cancelled')),
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE RESTRICT,
        UNIQUE (student_id, topic_id)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_student_goals_student ON student_goals(student_id, status);",
    """
    CREATE TABLE IF NOT EXISTS recommendation_history (
        recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        generated_at TEXT NOT NULL,
        context_topic_id TEXT,
        top_k INTEGER NOT NULL CHECK (top_k >= 1),
        payload_json TEXT NOT NULL,
        FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
        FOREIGN KEY (context_topic_id) REFERENCES topics(topic_id) ON DELETE SET NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_recommendation_history_student ON recommendation_history(student_id, recommendation_id);",
]

MIGRATIONS: Dict[int, Tuple[str, List[str]]] = {
    1: ("initial_trustlearn_schema", V1_STATEMENTS),
    2: ("add_progress_completed_at_and_indexes", V2_STATEMENTS),
    3: ("add_users_and_user_sessions", V3_STATEMENTS),
    4: ("add_assessments_table", V4_STATEMENTS),
    5: ("add_questions_bank_table", V5_STATEMENTS),
    6: ("add_pre_delivery_verifications_table", V6_STATEMENTS),
    7: ("add_tutor_messages_table", V7_STATEMENTS),
    8: ("add_verification_revisions_table", V8_STATEMENTS),
    9: ("add_verification_revision_capabilities", V9_STATEMENTS),
    10: ("add_ps4_goals_and_recommendation_history", V10_STATEMENTS),
}


def init_db(db_path: Optional[Union[str, Path]] = None) -> int:
    """Initialize SQLite schema and apply any pending versioned migrations."""
    with db_session(db_path) as conn:
        conn.execute(SCHEMA_MIGRATIONS_TABLE_SQL)
        rows = conn.execute("SELECT version FROM schema_migrations ORDER BY version ASC;").fetchall()
        applied_versions = {int(row["version"]) for row in rows}

        migrated_new_revision_capabilities = False
        for version in sorted(MIGRATIONS.keys()):
            if version in applied_versions:
                continue
            name, statements = MIGRATIONS[version]
            for stmt in statements:
                conn.execute(stmt)
            conn.execute(
                "INSERT INTO schema_migrations (version, name) VALUES (?, ?);",
                (version, name),
            )
            if version == 9:
                migrated_new_revision_capabilities = True

        if migrated_new_revision_capabilities:
            now = datetime.now(timezone.utc)
            expires = now + timedelta(days=get_revision_retention_days())
            chain_rows = conn.execute(
                """
                SELECT DISTINCT chain_id
                FROM verification_revisions
                WHERE chain_id IS NOT NULL;
                """
            ).fetchall()
            for chain_row in chain_rows:
                chain_id = str(chain_row["chain_id"])
                legacy_token = secrets.token_urlsafe(32)
                legacy_hash = hashlib.sha256(legacy_token.encode("utf-8")).hexdigest()
                conn.execute(
                    """
                    INSERT OR IGNORE INTO verification_revision_chains (
                        chain_id, owner_token_hash, created_at, expires_at
                    )
                    VALUES (?, ?, ?, ?);
                    """,
                    (
                        chain_id,
                        legacy_hash,
                        now.isoformat(timespec="seconds"),
                        expires.isoformat(timespec="seconds"),
                    ),
                )

        row = conn.execute("SELECT COALESCE(MAX(version), 0) AS max_ver FROM schema_migrations;").fetchone()
        return int(row["max_ver"]) if row else SCHEMA_VERSION


def get_schema_version(db_path: Optional[Union[str, Path]] = None) -> int:
    """Return the highest applied schema version, or 0 if uninitialized."""
    with db_session(db_path) as conn:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations';"
        ).fetchone()
        if not exists:
            return 0
        row = conn.execute("SELECT COALESCE(MAX(version), 0) AS max_ver FROM schema_migrations;").fetchone()
        return int(row["max_ver"]) if row else 0

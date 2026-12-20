"""SQLite connection lifecycle and transaction management."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator, Optional, Union

from backend.db.config import get_db_path


def get_connection(db_path: Optional[Union[str, Path]] = None) -> sqlite3.Connection:
    """Create a configured SQLite connection with foreign key enforcement."""
    resolved_path = get_db_path(db_path)
    is_memory = str(resolved_path) == ":memory:"
    if not is_memory:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(resolved_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    if not is_memory:
        conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Optional[Union[str, Path]] = None) -> Iterator[sqlite3.Connection]:
    """Provide a transactional SQLite session with automatic commit/rollback and close."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

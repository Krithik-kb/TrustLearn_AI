"""WAL-safe SQLite database restore utility for TrustLearn MVP."""

import argparse
from pathlib import Path
import shutil
import sqlite3
import sys
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.db.config import get_db_path


def verify_sqlite_backup(backup_path: Path) -> None:
    """Verify backup file exists and passes SQLite integrity and foreign-key checks."""
    if not backup_path.exists() or not backup_path.is_file():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    conn = sqlite3.connect(str(backup_path))
    try:
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()
        if not integrity or integrity[0] != "ok":
            raise RuntimeError(f"Backup integrity check failed: {integrity}")
        conn.execute("PRAGMA foreign_keys = ON;")
        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_violations:
            raise RuntimeError(f"Backup foreign-key check failed: {fk_violations}")
    finally:
        conn.close()


def restore_backup(backup_path: Path, target_db_path: Path) -> None:
    """Restore a verified SQLite backup and remove stale WAL/SHM sidecar files.

    IMPORTANT: Stop the backend service before calling this against a live database.
    """
    verify_sqlite_backup(backup_path)
    target_db_path.parent.mkdir(parents=True, exist_ok=True)
    if backup_path.resolve() == target_db_path.resolve():
        raise RuntimeError("Backup and target database paths must be different.")
    rollback_path = None
    if target_db_path.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%fZ")
        rollback_path = target_db_path.with_name(
            f"{target_db_path.stem}.pre_restore_{stamp}{target_db_path.suffix}"
        )
        shutil.copy2(target_db_path, rollback_path)

    # Remove stale WAL/SHM sidecar files so old WAL frames cannot corrupt/override the restored DB
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{target_db_path}{suffix}")
        if sidecar.exists():
            sidecar.unlink()

    shutil.copy2(backup_path, target_db_path)

    # Final post-copy integrity verification on restored destination
    verify_sqlite_backup(target_db_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Restore a verified SQLite backup after removing stale WAL/SHM files."
    )
    parser.add_argument("--backup", type=Path, required=True, help="Path to verified backup .db file")
    parser.add_argument(
        "--db",
        type=Path,
        default=get_db_path(),
        help="Target SQLite DB path (stop backend service before restoring)",
    )
    args = parser.parse_args()
    restore_backup(args.backup, args.db)
    print(f"Verified SQLite restore completed: {args.db}")


if __name__ == "__main__":
    main()

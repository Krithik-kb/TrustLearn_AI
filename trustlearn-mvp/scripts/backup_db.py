"""Consistent SQLite online backup utility for TrustLearn MVP."""

import argparse
import os
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.db.config import get_db_path


def create_backup(db_path: Path, backup_dir: Path) -> Path:
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found at {db_path}")
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%fZ")
    dest = backup_dir / f"trustlearn_backup_{stamp}.db"
    if dest.exists():
        raise RuntimeError(f"Refusing to overwrite existing backup: {dest}")

    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(dest))
    try:
        with dst_conn:
            src_conn.backup(dst_conn)
        check = dst_conn.execute("PRAGMA integrity_check;").fetchone()
        if not check or check[0] != "ok":
            raise RuntimeError(f"Backup integrity check failed: {check}")
    finally:
        dst_conn.close()
        src_conn.close()
    try:
        os.chmod(dest, 0o600)
    except (AttributeError, PermissionError, OSError):
        pass
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a verified SQLite online backup.")
    parser.add_argument("--db", type=Path, default=get_db_path(), help="Source SQLite DB path")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROJECT_ROOT / "backups",
        help="Destination directory for backup files",
    )
    args = parser.parse_args()
    out_file = create_backup(args.db, args.out_dir)
    print(f"Verified SQLite backup created: {out_file}")


if __name__ == "__main__":
    main()

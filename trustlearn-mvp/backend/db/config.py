"""Centralized SQLite database configuration."""

import os
from pathlib import Path
from typing import Optional, Union

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent
DEFAULT_DATASETS_DIR: Path = PROJECT_ROOT / "datasets"
DATASETS_DIR_ENV_VAR: str = "DATASETS_DIR"
DATASETS_DIR: Path = DEFAULT_DATASETS_DIR
DEFAULT_DB_PATH: Path = PROJECT_ROOT / "data" / "trustlearn.db"
DB_PATH_ENV_VAR: str = "TRUSTLEARN_DB_PATH"
SCHEMA_VERSION: int = 10

REVISION_RETENTION_DAYS_ENV_VAR: str = "TRUSTLEARN_REVISION_RETENTION_DAYS"
DEFAULT_REVISION_RETENTION_DAYS: int = 30


def get_revision_retention_days() -> int:
    """Return the configurable revision-chain retention period, with a safe default."""
    raw = os.getenv(REVISION_RETENTION_DAYS_ENV_VAR, str(DEFAULT_REVISION_RETENTION_DAYS)).strip()
    try:
        days = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_REVISION_RETENTION_DAYS
    return max(1, min(days, 3650))


def get_datasets_dir(datasets_dir: Optional[Union[str, Path]] = None) -> Path:
    """Resolve the active datasets directory from argument, DATASETS_DIR env var, or default."""
    if datasets_dir is not None:
        return Path(datasets_dir).resolve()
    env_val = os.getenv(DATASETS_DIR_ENV_VAR)
    if env_val and env_val.strip():
        return Path(env_val.strip()).resolve()
    return DEFAULT_DATASETS_DIR.resolve()


def get_db_path(db_path: Optional[Union[str, Path]] = None) -> Path:
    """Resolve the active SQLite database path from argument, env var, or default."""
    if db_path is not None:
        return Path(db_path)
    env_val = os.getenv(DB_PATH_ENV_VAR)
    if env_val and env_val.strip():
        return Path(env_val.strip())
    return DEFAULT_DB_PATH

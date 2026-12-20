"""Tests for final deployment preparation: rate limiting, SQLite backup/restore, and Dockerfile non-root."""

from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import pytest

from backend.auth.repository import create_user_account
from backend.db.config import DB_PATH_ENV_VAR
from backend.db.seed import seed_database
from backend.main import app
from backend.utils.rate_limiter import (
    document_verify_rate_limiter,
    login_rate_limiter,
    url_verify_rate_limiter,
    verify_rate_limiter,
)
from scripts.backup_db import create_backup


def test_login_rate_limiter_enforces_429_and_retry_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "rl_login.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    monkeypatch.setenv("TRUSTLEARN_LOGIN_RATE_LIMIT", "3")
    seed_database(db_path=db_file, strict=True)
    create_user_account(
        username="rl_stu001",
        password="StudentPass#001",
        role="student",
        student_id="STU_001",
        email="rl_stu001@example.edu",
        db_path=db_file,
    )
    login_rate_limiter.reset()

    client = TestClient(app)
    for _ in range(3):
        res = client.post(
            "/api/v1/auth/login",
            json={"username": "rl_stu001", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"username": "rl_stu001", "password": "StudentPass#001"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    login_rate_limiter.reset()


def test_url_verify_rate_limiter_enforces_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRUSTLEARN_URL_VERIFY_RATE_LIMIT", "2")
    url_verify_rate_limiter.reset()

    client = TestClient(app)
    for _ in range(2):
        res = client.post("/api/v1/verify/url", json={"url": "http://localhost:8000/"})
        assert res.status_code == 400

    blocked = client.post("/api/v1/verify/url", json={"url": "http://localhost:8000/"})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    url_verify_rate_limiter.reset()


def test_unauthenticated_verify_endpoints_enforce_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRUSTLEARN_VERIFY_RATE_LIMIT", "2")
    monkeypatch.setenv("TRUSTLEARN_DOCUMENT_VERIFY_RATE_LIMIT", "2")
    verify_rate_limiter.reset()
    document_verify_rate_limiter.reset()

    client = TestClient(app)

    # 1. /api/v1/verify
    for _ in range(2):
        res = client.post(
            "/api/v1/verify",
            json={"response_text": "A stack operates in LIFO order."},
        )
        assert res.status_code == 200
    blocked_v1 = client.post(
        "/api/v1/verify",
        json={"response_text": "A stack operates in LIFO order."},
    )
    assert blocked_v1.status_code == 429
    assert int(blocked_v1.headers["Retry-After"]) >= 1

    # 2. Legacy /verify and /trustscore share verify_rate_limiter
    verify_rate_limiter.reset()
    assert (
        client.post("/verify", json={"claim": "A stack operates in LIFO order."}).status_code
        == 200
    )
    assert (
        client.post("/trustscore", json={"claims": ["A stack operates in LIFO order."]}).status_code
        == 200
    )
    blocked_legacy = client.post(
        "/verify", json={"claim": "A stack operates in LIFO order."}
    )
    assert blocked_legacy.status_code == 429

    # 3. /api/v1/verify/document
    for _ in range(2):
        res_doc = client.post(
            "/api/v1/verify/document",
            files={"file": ("notes.txt", b"A stack operates in LIFO order.", "text/plain")},
        )
        assert res_doc.status_code == 200
    blocked_doc = client.post(
        "/api/v1/verify/document",
        files={"file": ("notes.txt", b"A stack operates in LIFO order.", "text/plain")},
    )
    assert blocked_doc.status_code == 429
    assert int(blocked_doc.headers["Retry-After"]) >= 1

    verify_rate_limiter.reset()
    document_verify_rate_limiter.reset()


def test_trusted_proxy_headers_ignore_spoofing_from_untrusted_peers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from starlette.requests import Request
    from backend.utils.rate_limiter import get_client_ip

    def _make_request(peer_host: str, headers: dict[str, str]) -> Request:
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/health",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "client": (peer_host, 12345),
        }
        return Request(scope)

    monkeypatch.setenv("TRUSTLEARN_TRUST_PROXY_HEADERS", "true")
    monkeypatch.delenv("TRUSTLEARN_TRUSTED_PROXY_IPS", raising=False)

    # Untrusted public peer cannot spoof X-Forwarded-For or X-Real-IP
    untrusted_req = _make_request(
        "203.0.113.99",
        {"X-Forwarded-For": "198.51.100.1", "X-Real-IP": "198.51.100.2"},
    )
    assert get_client_ip(untrusted_req) == "203.0.113.99"

    # Trusted Docker/loopback proxy IP is honored
    trusted_req = _make_request(
        "172.18.0.2",
        {"X-Forwarded-For": "198.51.100.5, 172.18.0.2"},
    )
    assert get_client_ip(trusted_req) == "198.51.100.5"


def test_docs_toggle_and_wal_safe_restore_removes_sidecars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from backend.main import is_docs_enabled
    from scripts.restore_db import restore_backup

    monkeypatch.setenv("TRUSTLEARN_ENABLE_DOCS", "false")
    assert is_docs_enabled() is False
    monkeypatch.setenv("TRUSTLEARN_ENABLE_DOCS", "true")
    assert is_docs_enabled() is True

    src_db = tmp_path / "src.db"
    seed_database(db_path=src_db, strict=True)
    backup_file = create_backup(src_db, tmp_path / "backups")

    target_db = tmp_path / "target.db"
    target_wal = tmp_path / "target.db-wal"
    target_shm = tmp_path / "target.db-shm"
    target_db.write_bytes(b"stale")
    target_wal.write_bytes(b"stale-wal")
    target_shm.write_bytes(b"stale-shm")

    restore_backup(backup_file, target_db)
    assert not target_wal.exists()
    assert not target_shm.exists()

    conn = sqlite3.connect(str(target_db))
    try:
        assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
        assert conn.execute("SELECT COUNT(*) FROM students;").fetchone()[0] == 35
    finally:
        conn.close()


def test_production_compose_and_caddy_hardening() -> None:
    root = Path(__file__).resolve().parent.parent
    dev_compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    prod_compose = (root / "docker-compose.prod.yml").read_text(encoding="utf-8")
    caddyfile = (root / "deploy" / "Caddyfile").read_text(encoding="utf-8")

    assert '"127.0.0.1:8000:8000"' in dev_compose
    assert "TRUSTLEARN_COOKIE_SECURE=true" in prod_compose
    assert "TRUSTLEARN_ENABLE_DOCS=false" in prod_compose
    assert "TRUSTLEARN_TRUST_PROXY_HEADERS=true" in prod_compose
    assert "TRUSTLEARN_PRODUCTION=true" in prod_compose
    assert "TRUSTLEARN_DOMAIN=${TRUSTLEARN_DOMAIN:?Set TRUSTLEARN_DOMAIN in .env}" in prod_compose
    assert "caddy:2-alpine" in prod_compose
    assert "reverse_proxy api:8000" in caddyfile


def test_production_config_rejects_insecure_values(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.main import validate_production_security_config

    monkeypatch.setenv("TRUSTLEARN_PRODUCTION", "true")
    monkeypatch.setenv("TRUSTLEARN_COOKIE_SECURE", "true")
    monkeypatch.setenv("TRUSTLEARN_DOMAIN", "trustlearn.example.edu")
    monkeypatch.setenv("TRUSTLEARN_ALLOWED_HOSTS", "trustlearn.example.edu")
    monkeypatch.setenv("TRUSTLEARN_CORS_ORIGINS", "https://trustlearn.example.edu")

    with pytest.raises(RuntimeError, match="TRUSTLEARN_DOMAIN"):
        validate_production_security_config()

    monkeypatch.setenv("TRUSTLEARN_DOMAIN", "trustlearn.example.org")
    monkeypatch.setenv("TRUSTLEARN_CORS_ORIGINS", "*")
    with pytest.raises(RuntimeError, match="Wildcard CORS"):
        validate_production_security_config()

    monkeypatch.setenv("TRUSTLEARN_CORS_ORIGINS", "http://trustlearn.example.org")
    with pytest.raises(RuntimeError, match="HTTPS"):
        validate_production_security_config()

    monkeypatch.setenv("TRUSTLEARN_CORS_ORIGINS", "https://trustlearn.example.org")
    monkeypatch.setenv("TRUSTLEARN_SERVICE_TOKEN", "replace-with-high-entropy-secret")
    with pytest.raises(RuntimeError, match="placeholder"):
        validate_production_security_config()


def test_security_headers_are_added_to_api_responses() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=" in response.headers["Permissions-Policy"]


def test_backup_filename_never_silently_overwrites(tmp_path: Path) -> None:
    db_file = tmp_path / "source.db"
    seed_database(db_path=db_file, strict=True)
    backup_dir = tmp_path / "backups"
    first = create_backup(db_file, backup_dir)
    second = create_backup(db_file, backup_dir)
    assert first != second
    assert first.exists()
    assert second.exists()


def test_sqlite_online_backup_and_restore_integrity(tmp_path: Path) -> None:
    db_file = tmp_path / "prod_source.db"
    seed_database(db_path=db_file, strict=True)

    backup_dir = tmp_path / "backups"
    backup_file = create_backup(db_file, backup_dir)
    assert backup_file.exists()

    conn = sqlite3.connect(str(backup_file))
    try:
        assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
        assert conn.execute("SELECT COUNT(*) FROM students;").fetchone()[0] == 35
        assert conn.execute("SELECT COUNT(*) FROM questions;").fetchone()[0] == 36
    finally:
        conn.close()


def test_dockerfile_uses_non_root_user_and_single_worker() -> None:
    root = Path(__file__).resolve().parent.parent
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    bootstrap = (root / "backend" / "bootstrap.py").read_text(encoding="utf-8")
    assert "USER trustlearn" in dockerfile
    assert "chown -R trustlearn:trustlearn /app" in dockerfile
    assert 'CMD ["python", "-m", "backend.bootstrap"]' in dockerfile
    assert "workers=1" in bootstrap

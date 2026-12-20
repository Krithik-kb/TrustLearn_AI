"""Tests for Milestone 5: Chatbot & LMS pre-delivery verification gate, versioning, and idempotency."""

from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from backend.db.config import DB_PATH_ENV_VAR, SCHEMA_VERSION
from backend.db.schema import get_schema_version
from backend.db.seed import seed_database
from backend.main import app


def test_pre_delivery_requires_authentication(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "pd_auth.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)

    client = TestClient(app)
    res = client.post(
        "/api/v1/verify/pre-delivery",
        json={"response_text": "A stack operates on LIFO order.", "content_key": "lesson-1"},
    )
    assert res.status_code == 401
    assert client.get("/api/v1/verify/pre-delivery/history").status_code == 401


def test_pre_delivery_block_regenerate_release_versioning_and_idempotency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "pd_flow.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    monkeypatch.setenv("TRUSTLEARN_SERVICE_TOKEN", "svc-test-secret-123")
    seed_database(db_path=db_file, strict=True)

    assert SCHEMA_VERSION >= 6
    assert get_schema_version(db_file) == SCHEMA_VERSION

    client = TestClient(app)
    headers = {"X-Service-Token": "svc-test-secret-123"}

    # 1. Contradicted draft -> BLOCK + regeneration_requested=True + released=False
    bad_res = client.post(
        "/api/v1/verify/pre-delivery",
        headers=headers,
        json={
            "source_system": "campus_tutor_bot",
            "content_key": "stack-intro-01",
            "response_text": "A stack operates on a First-In-First-Out (FIFO) order.",
            "idempotency_key": "pd-idem-v1",
        },
    )
    assert bad_res.status_code == 200
    bad_body = bad_res.json()
    assert bad_body["version"] == 1
    assert bad_body["release_decision"] == "BLOCK"
    assert bad_body["released"] is False
    assert bad_body["regeneration_requested"] is True
    assert bad_body["duplicate"] is False

    # Idempotent replay returns identical request_id without creating v2
    dup_res = client.post(
        "/api/v1/verify/pre-delivery",
        headers=headers,
        json={
            "source_system": "campus_tutor_bot",
            "content_key": "stack-intro-01",
            "response_text": "A stack operates on a First-In-First-Out (FIFO) order.",
            "idempotency_key": "pd-idem-v1",
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["duplicate"] is True
    assert dup_res.json()["request_id"] == bad_body["request_id"]

    # 2. Corrected draft submitted with parent_request_id -> version 2 -> RELEASE
    good_res = client.post(
        "/api/v1/verify/pre-delivery",
        headers=headers,
        json={
            "source_system": "campus_tutor_bot",
            "content_key": "stack-intro-01",
            "parent_request_id": bad_body["request_id"],
            "response_text": "A stack operates on a Last-In-First-Out (LIFO) order.",
            "idempotency_key": "pd-idem-v2",
        },
    )
    assert good_res.status_code == 200
    good_body = good_res.json()
    assert good_body["version"] == 2
    assert good_body["parent_request_id"] == bad_body["request_id"]
    assert good_body["release_decision"] == "RELEASE"
    assert good_body["released"] is True
    assert good_body["regeneration_requested"] is False

    # 3. Audit history reflects both versions in descending order
    hist_res = client.get(
        "/api/v1/verify/pre-delivery/history?source_system=campus_tutor_bot&content_key=stack-intro-01",
        headers=headers,
    )
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert hist["total"] == 2
    assert hist["items"][0]["version"] == 2
    assert hist["items"][0]["released"] is True
    assert hist["items"][1]["version"] == 1
    assert hist["items"][1]["released"] is False

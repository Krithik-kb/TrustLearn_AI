"""Regression tests for PS-2 correction and re-verification revisions."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest
import sqlite3

from backend.db.config import DB_PATH_ENV_VAR, SCHEMA_VERSION
from backend.db.schema import get_schema_version
from backend.db.seed import seed_database
from backend.db.connection import db_session
from backend.db.repositories import cleanup_expired_revision_chains
from backend.main import app


def _revision_payload(
    original: str,
    revised: str,
    parent: str | None = None,
    chain: str | None = None,
) -> dict:
    payload = {
        "original_response_text": original,
        "revised_response_text": revised,
        "source_context": "Computer Science - Data Structures",
    }
    if parent is not None:
        payload["parent_revision_id"] = parent
    if chain is not None:
        payload["chain_id"] = chain
    return payload


def test_revision_reverification_preserves_original_and_compares(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "revision.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    assert SCHEMA_VERSION == 10
    assert get_schema_version(db_file) == 10

    client = TestClient(app)
    original = "A stack operates on a First-In-First-Out (FIFO) order."
    revised = "A stack operates on a Last-In-First-Out (LIFO) order."

    response = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(original, revised),
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["revision_id"]) == 32
    assert len(body["chain_id"]) == 32
    assert body["parent_revision_id"] is None
    assert body["original_response_text"] == original
    assert body["revised_response_text"] == revised
    assert body["original_verification"]["verdict"] in {"misleading", "fabricated"}
    assert body["revised_verification"]["verdict"] == "trustworthy"
    assert body["comparison"]["verdict_changed"] is True
    assert body["comparison"]["trust_score_delta"] > 0
    assert body["comparison"]["flagged_claim_count_after"] <= body["comparison"]["flagged_claim_count_before"]
    assert body["comparison"]["improved"] is True
    assert body["comparison"]["guidance"]

    assert body["owner_token"]
    assert len(body["chain_id"]) == 32
    assert len(body["revision_id"]) == 32
    fetched = client.get(
        f"/api/v1/verify/revision/{body['revision_id']}",
        headers={"X-Revision-Owner-Token": body["owner_token"]},
    )
    assert fetched.status_code == 200
    assert fetched.json()["revision_id"] == body["revision_id"]
    assert fetched.json()["original_response_text"] == original
    assert fetched.json()["revised_response_text"] == revised


def test_revision_handles_empty_unchanged_and_unknown_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "revision_validation.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    client = TestClient(app)

    response = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("", "A stack follows LIFO order."),
    )
    assert response.status_code in {422}

    response = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("A stack follows LIFO order.", ""),
    )
    assert response.status_code in {422}

    response = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("A stack follows LIFO order.", "A stack follows LIFO order."),
    )
    assert response.status_code == 409
    assert "unchanged" in response.json()["detail"].lower()

    response = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            "A stack follows LIFO order.",
            "A stack follows FIFO order.",
            parent="vrr_missing",
        ),
        headers={"X-Revision-Owner-Token": "invalid-token"},
    )
    assert response.status_code == 403


def test_revision_chain_reuses_chain_and_reverifies_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "revision_chain.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    client = TestClient(app)

    first = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            "A stack follows FIFO order.",
            "A stack follows LIFO order.",
        ),
    ).json()

    second = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            first["revised_response_text"],
            "A stack follows LIFO order and queues follow FIFO order.",
            parent=first["revision_id"],
            chain=first["chain_id"],
        ),
        headers={"X-Revision-Owner-Token": first["owner_token"]},
    )
    assert second.status_code == 200
    body = second.json()
    assert body["chain_id"] == first["chain_id"]
    assert body["parent_revision_id"] == first["revision_id"]
    assert body["original_response_text"] == first["revised_response_text"]


def test_revision_that_remains_contradicted_is_preserved_with_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "revision_unresolved.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    client = TestClient(app)

    response = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            "A stack follows FIFO order.",
            "A queue removes the most recently inserted element first.",
        ),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["revised_verification"]["verdict"] in {"misleading", "fabricated"}
    assert body["comparison"]["improved"] is False
    assert len(body["comparison"]["guidance"]) >= 1


def test_revision_owner_authorization_retrieval_delete_and_cross_chain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "revision_authorization.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    client = TestClient(app)

    first = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("A stack follows FIFO order.", "A stack follows LIFO order."),
    )
    assert first.status_code == 200
    first_body = first.json()
    owner = first_body["owner_token"]

    second_chain = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("A queue follows LIFO order.", "A queue follows FIFO order."),
    )
    assert second_chain.status_code == 200
    second_body = second_chain.json()

    missing_get = client.get(f"/api/v1/verify/revision/{first_body['revision_id']}")
    invalid_get = client.get(
        f"/api/v1/verify/revision/{first_body['revision_id']}",
        headers={"X-Revision-Owner-Token": "invalid-owner-token"},
    )
    assert missing_get.status_code == 403
    assert invalid_get.status_code == 403
    assert missing_get.json()["detail"] == invalid_get.json()["detail"]

    valid_get = client.get(
        f"/api/v1/verify/revision/{first_body['revision_id']}",
        headers={"X-Revision-Owner-Token": owner},
    )
    assert valid_get.status_code == 200

    missing_owner_extend = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            first_body["revised_response_text"],
            "A stack follows LIFO order and a queue follows FIFO order.",
            parent=first_body["revision_id"],
            chain=first_body["chain_id"],
        ),
    )
    invalid_owner_extend = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            first_body["revised_response_text"],
            "A stack follows LIFO order and a queue follows FIFO order.",
            parent=first_body["revision_id"],
            chain=first_body["chain_id"],
        ),
        headers={"X-Revision-Owner-Token": "invalid-owner-token"},
    )
    assert missing_owner_extend.status_code == 403
    assert invalid_owner_extend.status_code == 403

    wrong_owner_get = client.get(
        f"/api/v1/verify/revision/{first_body['revision_id']}",
        headers={"X-Revision-Owner-Token": second_body["owner_token"]},
    )
    assert wrong_owner_get.status_code == 403

    wrong_owner_extend = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            first_body["revised_response_text"],
            "A stack follows LIFO order and a queue follows FIFO order.",
            parent=first_body["revision_id"],
            chain=first_body["chain_id"],
        ),
        headers={"X-Revision-Owner-Token": second_body["owner_token"]},
    )
    assert wrong_owner_extend.status_code == 403

    wrong_owner_delete = client.delete(
        f"/api/v1/verify/revision/chain/{first_body['chain_id']}",
        headers={"X-Revision-Owner-Token": second_body["owner_token"]},
    )
    assert wrong_owner_delete.status_code == 403
    missing_owner_delete = client.delete(
        f"/api/v1/verify/revision/chain/{first_body['chain_id']}"
    )
    invalid_owner_delete = client.delete(
        f"/api/v1/verify/revision/chain/{first_body['chain_id']}",
        headers={"X-Revision-Owner-Token": "invalid-owner-token"},
    )
    assert missing_owner_delete.status_code == 403
    assert invalid_owner_delete.status_code == 403

    owner_delete = client.delete(
        f"/api/v1/verify/revision/chain/{first_body['chain_id']}",
        headers={"X-Revision-Owner-Token": owner},
    )
    assert owner_delete.status_code == 200
    assert owner_delete.json()["deleted"] is True
    assert owner_delete.json()["revision_count"] >= 1

    after_delete = client.get(
        f"/api/v1/verify/revision/{first_body['revision_id']}",
        headers={"X-Revision-Owner-Token": owner},
    )
    assert after_delete.status_code == 403


def test_revision_parent_mismatch_and_same_chain_requirements(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "revision_parent.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    client = TestClient(app)

    first = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("A stack follows FIFO order.", "A stack follows LIFO order."),
    ).json()

    mismatch = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            "Unrelated original text.",
            "A stack follows LIFO order.",
            parent=first["revision_id"],
            chain=first["chain_id"],
        ),
        headers={"X-Revision-Owner-Token": first["owner_token"]},
    )
    assert mismatch.status_code == 409
    assert "does not match" in mismatch.json()["detail"].lower()

    unknown_parent = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload(
            "A stack follows LIFO order.",
            "A stack follows LIFO order and a queue follows FIFO order.",
            parent="rev_missing_full_id",
            chain=first["chain_id"],
        ),
        headers={"X-Revision-Owner-Token": first["owner_token"]},
    )
    assert unknown_parent.status_code == 404


def test_revision_expiry_cleanup_and_transactional_delete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "revision_cleanup.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(db_file))
    seed_database(db_path=db_file, strict=True)
    client = TestClient(app)

    first = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("A stack follows FIFO order.", "A stack follows LIFO order."),
    ).json()

    with db_session(db_file) as conn:
        conn.execute(
            "UPDATE verification_revision_chains SET expires_at = '2000-01-01T00:00:00+00:00' WHERE chain_id = ?;",
            (first["chain_id"],),
        )

    expired_get = client.get(
        f"/api/v1/verify/revision/{first['revision_id']}",
        headers={"X-Revision-Owner-Token": first["owner_token"]},
    )
    assert expired_get.status_code == 410
    assert cleanup_expired_revision_chains(db_file) == 0

    with db_session(db_file) as conn:
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM verification_revisions WHERE chain_id = ?;",
            (first["chain_id"],),
        ).fetchone()["c"] == 0
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM verification_revision_chains WHERE chain_id = ?;",
            (first["chain_id"],),
        ).fetchone()["c"] == 0

    second = client.post(
        "/api/v1/verify/revision",
        json=_revision_payload("A queue follows LIFO order.", "A queue follows FIFO order."),
    ).json()

    with db_session(db_file) as conn:
        conn.execute(
            """
            CREATE TRIGGER block_revision_chain_delete
            BEFORE DELETE ON verification_revision_chains
            BEGIN
                SELECT RAISE(ABORT, 'test deletion failure');
            END;
            """
        )

    with pytest.raises(sqlite3.IntegrityError):
        from backend.db.repositories import delete_authorized_revision_chain

        delete_authorized_revision_chain(
            chain_id=second["chain_id"],
            owner_token=second["owner_token"],
            db_path=db_file,
        )

    with db_session(db_file) as conn:
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM verification_revisions WHERE chain_id = ?;",
            (second["chain_id"],),
        ).fetchone()["c"] == 1
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM verification_revision_chains WHERE chain_id = ?;",
            (second["chain_id"],),
        ).fetchone()["c"] == 1


def test_revision_migration_from_v7_and_fresh_v10(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import backend.db.schema as schema_module
    from backend.db.schema import init_db

    db_file = tmp_path / "revision_migration.db"
    original_migrations = dict(schema_module.MIGRATIONS)
    monkeypatch.setattr(
        schema_module,
        "MIGRATIONS",
        {v: data for v, data in original_migrations.items() if v <= 7},
    )
    assert init_db(db_file) == 7

    monkeypatch.setattr(
        schema_module,
        "MIGRATIONS",
        original_migrations,
    )
    assert init_db(db_file) == 10

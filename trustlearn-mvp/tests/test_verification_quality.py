"""Tests for Milestone 6: epistemic classification, citation validation, and quality checks."""

from fastapi.testclient import TestClient

from backend.main import app


def test_epistemic_classification_and_citation_validation() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/v1/verify",
        json={
            "response_text": (
                "A stack operates on a Last-In-First-Out (LIFO) order. "
                "I think stacks feel cleaner than queues. "
                "Assuming an array is unsorted, binary search might be slower. "
                "According to MIT Notes, a stack operates on First-In-First-Out (FIFO) order."
            )
        },
    )
    assert res.status_code == 200
    body = res.json()
    details = body["claim_details"]
    assert len(details) == 4
    assert details[0]["epistemic_type"] == "FACT"
    assert details[0]["label"] == "SUPPORTED"
    assert details[1]["epistemic_type"] == "OPINION"
    assert details[2]["epistemic_type"] == "ASSUMPTION"
    assert details[3]["label"] == "CONTRADICTED"
    assert any("fabricated citation" in issue.lower() for issue in details[3]["citation_issues"])
    assert any("fabricated citation" in issue.lower() for issue in body["issues"])


def test_unsafe_inline_citation_url_is_flagged() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/v1/verify",
        json={"response_text": "See http://localhost:8080/secret for binary search details."},
    )
    assert res.status_code == 200
    body = res.json()
    assert any("unsafe inline citation url" in issue.lower() for issue in body["issues"])

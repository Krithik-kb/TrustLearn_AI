"""Comprehensive test suite for Official AMYPO PS-2 POST /api/v1/verify endpoint and metrics."""

import inspect
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.ps2_analysis_service import PS2AnalysisService
from backend.schemas.api_v1 import VerifyRequestV1, VerifyResponseV1

client = TestClient(app)
ps2_service = PS2AnalysisService()


class TestOfficialApiV1Verify:
    """Test suite evaluating all 20 required PS-2 official API and metric scenarios."""

    # 1. Empty response handling
    def test_1_empty_response_text_bad_request(self) -> None:
        payload = {"response_text": ""}
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code in {400, 422}

    # 2. Single supported claim
    def test_2_single_supported_claim_trustworthy(self) -> None:
        payload = {
            "response_text": "A stack operates on a Last-In-First-Out (LIFO) order."
        }
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["verdict"] == "trustworthy"
        assert data["reliability_score"] >= 80.0
        assert data["hallucination_probability"] <= 0.20
        assert data["factual_consistency"] >= 0.80
        assert len(data["flagged_spans"]) == 0

    # 3. Single contradicted claim
    def test_3_single_contradicted_claim_flagged(self) -> None:
        payload = {
            "response_text": "A stack removes elements in First-In-First-Out order."
        }
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["verdict"] in {"misleading", "fabricated"}
        assert data["reliability_score"] <= 39.0
        assert data["hallucination_probability"] >= 0.50
        assert len(data["flagged_spans"]) >= 1

    # 4. Partially supported claim
    def test_4_partially_supported_claim(self) -> None:
        payload = {
            "response_text": "Hash tables guarantee O(1) lookup time under all circumstances without exception."
        }
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["verdict"] in {"partially_reliable", "misleading"}
        assert 0.0 <= data["reliability_score"] <= 100.0

    # 5. Insufficient evidence
    def test_5_insufficient_evidence_unverifiable(self) -> None:
        payload = {
            "response_text": "Alan Turing developed 1946 quantum banking software."
        }
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["verdict"] == "unverifiable"
        assert len(data["flagged_spans"]) >= 1
        assert data["flagged_spans"][0]["label"] == "INSUFFICIENT_EVIDENCE"

    # 6. Multiple claims
    def test_6_multiple_claims(self) -> None:
        payload = {
            "response_text": "A stack operates on a Last-In-First-Out (LIFO) order. A queue processes elements in First-In-First-Out order."
        }
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["claims_evaluated"] == 2
        assert data["verdict"] == "trustworthy"

    # 7. Flagged span extraction
    def test_7_flagged_span_offsets(self) -> None:
        text = "A stack operates on a Last-In-First-Out (LIFO) order. A stack removes elements in First-In-First-Out order."
        payload = {"response_text": text}
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert len(data["flagged_spans"]) >= 1
        span = data["flagged_spans"][0]
        assert "start" in span and "end" in span
        assert text[span["start"]:span["end"]] == span["text"]

    # 8. Flagged span reason string
    def test_8_flagged_span_reason(self) -> None:
        payload = {"response_text": "A stack removes elements in First-In-First-Out order."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        span = data["flagged_spans"][0]
        assert len(span["reason"]) > 10
        assert "contradicted" in span["reason"].lower() or "reference evidence" in span["reason"].lower()

    # 9. Hallucination probability bounds
    def test_9_hallucination_probability_bounds(self) -> None:
        payload = {"response_text": "Binary search algorithm runs in O(log n) time on sorted collections."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        assert 0.0 <= data["hallucination_probability"] <= 1.0

    # 10. Confidence bounds
    def test_10_confidence_bounds(self) -> None:
        payload = {"response_text": "MergeSort has a worst-case time complexity of O(n log n)."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        assert 0.0 <= data["confidence"] <= 1.0

    # 11. Factual consistency bounds
    def test_11_factual_consistency_bounds(self) -> None:
        payload = {"response_text": "Linked list nodes store data and pointers to next nodes."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        assert 0.0 <= data["factual_consistency"] <= 1.0

    # 12. Source credibility behavior
    def test_12_source_credibility_behavior(self) -> None:
        payload = {"response_text": "Array elements are stored in contiguous memory locations."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        assert 0.0 <= data["source_credibility"] <= 1.0
        assert data["source_credibility"] >= 0.7  # High authority Wikipedia/NIST evidence

    # 13. Verdict mapping
    def test_13_verdict_mapping_validity(self) -> None:
        valid_verdicts = {"trustworthy", "partially_reliable", "misleading", "fabricated", "unverifiable"}
        payload = {"response_text": "A queue operates on a First-In-First-Out (FIFO) order."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        assert data["verdict"] in valid_verdicts

    # 14. Correction recommendations
    def test_14_correction_recommendations(self) -> None:
        payload = {"response_text": "A stack removes elements in First-In-First-Out order."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        assert len(data["correction_recommendations"]) >= 1
        rec = data["correction_recommendations"][0]
        assert "review" in rec.lower() or "correct" in rec.lower()

    # 15. Official API request schema
    def test_15_official_api_request_schema(self) -> None:
        req = VerifyRequestV1(response_text="Test claim", source_context="Context doc")
        assert req.response_text == "Test claim"
        assert req.source_context == "Context doc"

    # 16. Official API response schema
    def test_16_official_api_response_schema(self) -> None:
        payload = {"response_text": "A stack operates on a Last-In-First-Out (LIFO) order."}
        response = client.post("/api/v1/verify", json=payload)
        data = response.json()

        resp_obj = VerifyResponseV1(**data)
        assert resp_obj.reliability_score >= 0.0
        assert resp_obj.verdict == "trustworthy"

    # 17. Source context handling
    def test_17_source_context_handling(self) -> None:
        payload = {
            "response_text": "A custom binary tree algorithm operates with zero latency.",
            "source_context": "A custom binary tree algorithm operates with zero latency."
        }
        response = client.post("/api/v1/verify", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["claims_evaluated"] == 1

    # 18. Benchmark leakage protection
    def test_18_benchmark_leakage_protection(self) -> None:
        """Verify production code strictly DOES NOT import or reference verification_benchmark.csv in executable code."""
        import backend.services.ps2_analysis_service as mod1
        import backend.services.response_analyzer as mod2
        import backend.services.verification_service as mod3
        import backend.services.trustscore_service as mod4

        for mod in [mod1, mod2, mod3, mod4]:
            source_code = inspect.getsource(mod)
            if '"""' in source_code:
                # Remove header docstring block
                source_code = source_code.split('"""', 2)[-1]
            assert "verification_benchmark.csv" not in source_code
            assert "expected_label" not in source_code

    # 19. Backward compatibility with existing /verify
    def test_19_legacy_verify_endpoint_backward_compatibility(self) -> None:
        payload = {"claim": "A stack operates on a Last-In-First-Out (LIFO) order.", "topic_id": "TOPIC_007"}
        response = client.post("/verify", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["predicted_label"] == "SUPPORTED"

    # 20. Existing TrustScore endpoint backward compatibility
    def test_20_legacy_trustscore_endpoint_backward_compatibility(self) -> None:
        payload = {
            "content_id": "CNT_002",
            "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."]
        }
        response = client.post("/trustscore", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["trust_score"] >= 70.0

    # 21. Source context forwarding consistency & absent baseline preservation
    def test_21_source_context_forwarding_and_absent_baseline(self) -> None:
        claim = "A custom binary tree algorithm operates with zero latency."
        no_ctx_res = client.post("/api/v1/verify", json={"response_text": claim})
        with_ctx_res = client.post(
            "/api/v1/verify",
            json={"response_text": claim, "source_context": claim},
        )
        assert no_ctx_res.status_code == 200
        assert with_ctx_res.status_code == 200

        no_ctx_data = no_ctx_res.json()
        with_ctx_data = with_ctx_res.json()

        # Absent source_context preserves baseline INSUFFICIENT_EVIDENCE / unverifiable
        assert no_ctx_data["verdict"] == "unverifiable"
        assert no_ctx_data["flagged_spans"][0]["label"] == "INSUFFICIENT_EVIDENCE"

        # Provided matching source_context boosts both flagged_spans and reliability_score consistently
        assert with_ctx_data["flagged_spans"][0]["label"] == "PARTIALLY_SUPPORTED"
        assert with_ctx_data["reliability_score"] > no_ctx_data["reliability_score"]

"""Unit, integration, and security audit tests for the TrustScore Engine (PS-2)."""

import inspect
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.trustscore_service import TrustScoreService, ContentTrustRequest

client = TestClient(app)
service = TrustScoreService()


class TestTrustScoreService:
    """Unit tests for TrustScore calculations."""

    def test_strongly_supported_claim_trust(self) -> None:
        claim = "A stack operates on a Last-In-First-Out (LIFO) order."
        res = service.calculate_claim_trust(claim=claim, topic_id="TOPIC_007")

        assert 75.0 <= res.trust_score <= 100.0
        assert res.predicted_label == "SUPPORTED"
        assert res.evidence_support >= 0.75
        assert res.source_authority >= 0.90  # High authority Wikipedia
        assert res.contradiction_penalty == 0.0
        assert "supported by relevant evidence" in res.explanation.lower()

    def test_contradicted_claim_trust(self) -> None:
        claim = "A stack removes elements in First-In-First-Out order."
        res = service.calculate_claim_trust(claim=claim, topic_id="TOPIC_007")

        assert res.trust_score <= 35.0
        assert res.predicted_label == "CONTRADICTED"
        assert res.contradiction_penalty >= 50.0
        assert "contradicted" in res.explanation.lower()

    def test_partially_supported_claim_trust(self) -> None:
        claim = "Hash tables guarantee O(1) lookup time under all circumstances without exception."
        res = service.calculate_claim_trust(claim=claim, topic_id="TOPIC_005")

        assert res.predicted_label == "PARTIALLY_SUPPORTED"
        assert 40.0 <= res.trust_score <= 80.0
        assert "partial support" in res.explanation.lower()

    def test_insufficient_evidence_claim_trust(self) -> None:
        claim = "Quantum arrays execute matrix multiplication in sub-nanosecond speeds."
        res = service.calculate_claim_trust(claim=claim, topic_id="TOPIC_001")

        assert res.predicted_label == "INSUFFICIENT_EVIDENCE"
        assert res.trust_score < 50.0
        assert "insufficient" in res.explanation.lower()

    def test_high_vs_medium_authority_source(self) -> None:
        # High authority evidence (EVD_001 Wikipedia) vs synthetic curriculum
        res_high = service.calculate_claim_trust(
            claim="Array elements are stored in contiguous memory locations.", topic_id="TOPIC_001"
        )
        res_med = service.calculate_claim_trust(
            claim="Inserting an element at the head of a singly linked list takes O(1) time.", topic_id="TOPIC_006"
        )

        assert res_high.source_authority >= 0.90  # Wikipedia (high)
        assert res_med.source_authority <= 0.80   # Synthetic curriculum (medium)
        assert res_high.source_authority > res_med.source_authority


    def test_multiple_claims_content_trust(self) -> None:
        claims = [
            "A stack operates on a Last-In-First-Out (LIFO) order.",
            "A queue operates on a First-In-First-Out (FIFO) order."
        ]
        req = ContentTrustRequest(content_id="CNT_002", claims=claims, topic_id="TOPIC_007")
        res = service.calculate_content_trust(req)

        assert res.trust_score >= 75.0
        assert res.trust_status in {"HIGH_TRUST", "MODERATE_TRUST"}
        assert res.claims_evaluated == 2
        assert res.evidence_coverage == 1.0

    def test_contradicted_claim_penalty_on_content_trust(self) -> None:
        # One valid claim + one contradicted claim
        claims = [
            "A stack operates on a Last-In-First-Out (LIFO) order.",
            "A stack removes elements in First-In-First-Out order."
        ]
        req = ContentTrustRequest(content_id="CNT_002", claims=claims, topic_id="TOPIC_007")
        res = service.calculate_content_trust(req)

        # Contradiction penalty must cap max content trust at 39.0
        assert res.trust_score <= 39.0
        assert res.trust_status == "VERY_LOW_TRUST"
        assert "contradicted" in res.explanation.lower()

    def test_no_claims_data_unavailable(self) -> None:
        req = ContentTrustRequest(content_id="CNT_001", claims=[], topic_id="TOPIC_001")
        res = service.calculate_content_trust(req)

        assert res.trust_score == 0.0
        assert res.trust_status == "CLAIM_DATA_UNAVAILABLE"
        assert res.claims_evaluated == 0
        assert res.evidence_coverage == 0.0
        assert "no explicit claim data" in res.explanation.lower()
        assert len(res.limitations) > 0

    def test_score_bounds_and_determinism(self) -> None:
        claims = ["Binary search requires a sorted array and runs in O(log n) time."]
        req = ContentTrustRequest(content_id="CNT_004", claims=claims, topic_id="TOPIC_003")
        
        res1 = service.calculate_content_trust(req)
        res2 = service.calculate_content_trust(req)

        assert 0.0 <= res1.trust_score <= 100.0
        assert res1.model_dump() == res2.model_dump()


class TestTrustScoreSecurityAudit:
    """Security and Anti-Data-Leakage Isolation Audit Tests."""

    def test_anti_data_leakage_assurance(self) -> None:
        """Verify production TrustScore service code does NOT reference or load verification_benchmark.csv."""
        source_code = inspect.getsource(TrustScoreService)
        assert "verification_benchmark" not in source_code
        assert "expected_label" not in source_code
        assert "benchmark" not in source_code

    def test_personalization_trustscore_independence(self) -> None:
        """Verify Personalization Service does NOT import or depend on TrustScore Service."""
        from backend.services.personalization_service import PersonalizationService
        source_code = inspect.getsource(PersonalizationService)
        assert "TrustScore" not in source_code
        assert "trustscore" not in source_code


class TestTrustScoreAPI:
    """API Endpoint integration tests."""

    def test_post_trustscore_endpoint(self) -> None:
        payload = {
            "content_id": "CNT_002",
            "claims": ["A stack operates on a Last-In-First-Out (LIFO) order."],
            "topic_id": "TOPIC_007"
        }
        response = client.post("/trustscore", json=payload)
        assert response.status_code == 200
        data = response.json()
        
        assert data["trust_score"] >= 75.0
        assert data["trust_status"] in {"HIGH_TRUST", "MODERATE_TRUST"}
        assert data["claims_evaluated"] == 1
        assert len(data["claim_results"]) == 1

    def test_post_trustscore_no_claims_endpoint(self) -> None:
        payload = {
            "content_id": "CNT_001",
            "claims": []
        }
        response = client.post("/trustscore", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["trust_score"] == 0.0
        assert data["trust_status"] == "CLAIM_DATA_UNAVAILABLE"

    def test_claim_trust_preserves_verification_evidence_provenance(self) -> None:
        """ClaimTrustResult preserves actual VerificationService evidence records without fabrication."""
        from backend.services.verification_service import VerificationService

        claim = "A stack operates on a Last-In-First-Out (LIFO) order."
        v_res = VerificationService().verify_claim(claim=claim, topic_id="TOPIC_007")
        c_res = service.calculate_claim_trust(claim=claim, topic_id="TOPIC_007")

        assert len(c_res.evidence) == len(v_res.evidence)
        assert len(c_res.evidence) >= 1
        top_ev = c_res.evidence[0]
        assert top_ev.evidence_id == v_res.evidence[0].evidence_id
        assert top_ev.evidence_text == v_res.evidence[0].evidence_text
        assert top_ev.source_name == v_res.evidence[0].source_name
        assert top_ev.source_url == v_res.evidence[0].source_url
        assert top_ev.source_authority == v_res.evidence[0].source_authority
        assert top_ev.relevance_score == v_res.evidence[0].relevance_score

    def test_claim_trust_empty_evidence_and_backward_compatible_default(self) -> None:
        """ClaimTrustResult handles empty evidence and defaults evidence=[] when omitted."""
        from backend.schemas.trustscore import ClaimTrustResult

        unverified = service.calculate_claim_trust(
            claim="Quantum arrays execute matrix multiplication in sub-nanosecond speeds."
        )
        assert unverified.evidence == []

        minimal = ClaimTrustResult(
            claim="Test claim",
            predicted_label="SUPPORTED",
            trust_score=90.0,
            evidence_support=0.9,
            evidence_relevance=0.9,
            source_authority=1.0,
            verification_consistency=1.0,
            contradiction_penalty=0.0,
            explanation="Test explanation"
        )
        assert minimal.evidence == []

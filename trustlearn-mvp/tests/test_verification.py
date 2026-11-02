"""Unit, integration, and benchmark evaluation tests for the Verification Engine (PS-2)."""

import os
import csv
from collections import Counter
from typing import Dict, List
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.verification_service import VerificationService
from backend.utils.text_similarity import normalize_text, extract_tokens

client = TestClient(app)
service = VerificationService()

DATASETS_DIR = os.path.join(os.path.dirname(__file__), "..", "datasets")


def load_evidence_records() -> Dict[str, Dict[str, str]]:
    filepath = os.path.join(DATASETS_DIR, "evidence.csv")
    with open(filepath, mode="r", encoding="utf-8") as f:
        return {r["evidence_id"]: r for r in csv.DictReader(f)}


class TestVerificationUnit:
    """Unit tests for verification components."""

    def test_claim_normalization(self) -> None:
        raw = "   A  Stack (LIFO)  Data Structure!  "
        normalized = normalize_text(raw)
        assert normalized == "a stack (lifo) data structure"

    def test_supported_claim(self) -> None:
        claim = "A stack operates on a Last-In-First-Out (LIFO) order."
        res = service.verify_claim(claim=claim, topic_id="TOPIC_007")
        
        assert res.predicted_label == "SUPPORTED"
        assert res.signals.evidence_relevance_score >= 0.35
        assert res.signals.support_score >= 0.35
        assert res.signals.contradiction_score < 0.25
        assert len(res.explanation) > 0
        assert len(res.evidence) > 0
        assert res.evidence[0].evidence_id == "EVD_003"

    def test_contradicted_claim(self) -> None:
        claim = "A stack removes elements in First-In-First-Out order."
        res = service.verify_claim(claim=claim, topic_id="TOPIC_007")
        
        assert res.predicted_label == "CONTRADICTED"
        assert res.signals.contradiction_score >= 0.40
        assert len(res.explanation) > 0
        assert "contradicted" in res.explanation.lower()

    def test_partially_supported_claim(self) -> None:
        claim = "Hash tables guarantee O(1) lookup time under all circumstances without exception."
        res = service.verify_claim(claim=claim, topic_id="TOPIC_005")
        
        assert res.predicted_label == "PARTIALLY_SUPPORTED"
        assert len(res.explanation) > 0

    def test_insufficient_evidence_claim(self) -> None:
        claim = "Quantum arrays execute matrix multiplication in sub-nanosecond speeds."
        res = service.verify_claim(claim=claim, topic_id="TOPIC_001")
        
        assert res.predicted_label == "INSUFFICIENT_EVIDENCE"
        assert res.signals.evidence_relevance_score < 0.35 or "insufficiently" in res.explanation.lower()

    def test_evidence_retrieval_relevance_ranking(self) -> None:
        claim = "Binary search algorithm exhibits logarithmic time complexity on sorted input."
        res = service.verify_claim(claim=claim)
        
        assert len(res.evidence) > 0
        # Highly relevant evidence (EVD_005) must be ranked first
        assert res.evidence[0].evidence_id == "EVD_005"
        assert res.evidence[0].relevance_score > 0.30


    def test_topic_filtering_boost(self) -> None:
        claim = "Elements are stored in adjacent memory locations."
        res_with_topic = service.verify_claim(claim=claim, topic_id="TOPIC_001")
        res_without_topic = service.verify_claim(claim=claim)
        
        # Topic boost should increase topic_001 evidence score
        assert res_with_topic.evidence[0].relevance_score >= res_without_topic.evidence[0].relevance_score

    def test_topicless_verification(self) -> None:
        claim = "A queue operates on a First-In-First-Out (FIFO) order."
        res = service.verify_claim(claim=claim, topic_id=None)
        
        assert res.predicted_label == "SUPPORTED"
        assert res.evidence[0].evidence_id == "EVD_004"

    def test_evidence_metadata_matches_csv(self) -> None:
        ev_db = load_evidence_records()
        claim = "MergeSort has a worst-case time complexity of O(n log n)."
        res = service.verify_claim(claim=claim, topic_id="TOPIC_004")
        
        for item in res.evidence:
            assert item.evidence_id in ev_db
            csv_record = ev_db[item.evidence_id]
            assert item.source_name == csv_record["source_name"]
            assert item.source_url == csv_record["source_url"]
            assert item.source_authority == csv_record["source_authority"]

    def test_determinism(self) -> None:
        claim = "Breadth-First Search (BFS) uses a queue data structure."
        res1 = service.verify_claim(claim=claim, topic_id="TOPIC_011")
        res2 = service.verify_claim(claim=claim, topic_id="TOPIC_011")
        
        assert res1.model_dump() == res2.model_dump()

    def test_empty_claim_rejection(self) -> None:
        with pytest.raises(ValueError):
            service.verify_claim(claim="")

        with pytest.raises(ValueError):
            service.verify_claim(claim="   ")

    def test_anti_data_leakage_assurance(self) -> None:
        """Verify production service code does NOT reference or load verification_benchmark.csv."""
        import inspect
        source_code = inspect.getsource(VerificationService)
        assert "verification_benchmark" not in source_code
        assert "expected_label" not in source_code


class TestVerificationAPI:
    """API endpoint integration tests."""

    def test_post_verify_endpoint_supported(self) -> None:
        payload = {
            "claim": "A stack operates on a Last-In-First-Out (LIFO) order.",
            "topic_id": "TOPIC_007"
        }
        response = client.post("/verify", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["predicted_label"] == "SUPPORTED"
        assert data["signals"]["evidence_count"] >= 1

    def test_post_verify_empty_claim_bad_request(self) -> None:
        payload = {"claim": "", "topic_id": "TOPIC_001"}
        response = client.post("/verify", json=payload)
        assert response.status_code == 422 or response.status_code == 400


class TestVerificationBenchmarkEvaluation:
    """TEST-ONLY evaluation suite comparing production predictions against ground-truth labels in benchmark.csv."""

    def test_evaluate_benchmark_dataset(self) -> None:
        benchmark_filepath = os.path.join(DATASETS_DIR, "verification_benchmark.csv")
        assert os.path.exists(benchmark_filepath), "verification_benchmark.csv must exist"

        with open(benchmark_filepath, mode="r", encoding="utf-8") as f:
            benchmark_rows = list(csv.DictReader(f))

        total_cases = len(benchmark_rows)
        correct_cases = 0
        incorrect_cases = 0

        confusion_matrix: Dict[str, Dict[str, int]] = {
            "SUPPORTED": Counter(),
            "CONTRADICTED": Counter(),
            "PARTIALLY_SUPPORTED": Counter(),
            "INSUFFICIENT_EVIDENCE": Counter()
        }

        print("\n" + "=" * 60)
        print("RUNNING BENCHMARK EVALUATION (PS-2 BASELINE ENGINE)")
        print("=" * 60)

        for row in benchmark_rows:
            bmk_id = row["benchmark_id"]
            topic_id = row["topic_id"]
            claim = row["claim"]
            expected_label = row["expected_label"]

            # Run production verification engine (passing ONLY claim and topic_id, NOT expected_label)
            res = service.verify_claim(claim=claim, topic_id=topic_id)
            predicted_label = res.predicted_label

            confusion_matrix[expected_label][predicted_label] += 1

            if predicted_label == expected_label:
                correct_cases += 1
            else:
                incorrect_cases += 1
                print(f"Mismatch [{bmk_id}]: Claim='{claim[:45]}...' | Expected={expected_label} | Predicted={predicted_label}")

        accuracy = (correct_cases / total_cases) * 100.0

        print("-" * 60)
        print(f"Total Benchmark Cases Evaluated: {total_cases}")
        print(f"Correct Predictions:            {correct_cases}")
        print(f"Incorrect Predictions:          {incorrect_cases}")
        print(f"Overall Accuracy:               {accuracy:.2f}%")
        print("-" * 60)

        # Assert baseline accuracy threshold (e.g. >= 80% accuracy on standard benchmark cases)
        assert accuracy >= 80.0, f"Benchmark baseline accuracy ({accuracy:.2f}%) below target 80.0%"

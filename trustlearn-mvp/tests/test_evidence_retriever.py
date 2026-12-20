"""Unit and integration tests for Subject-Aware Semantic Evidence Retrieval (Substep 2.3.1)."""

import csv
import inspect
import os
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.evidence_retriever import (
    SubjectAwareEvidenceRetriever,
    canonicalize_technical_text,
    extract_semantic_tokens,
    extract_subjects,
)
from backend.services.verification_service import VerificationService

client = TestClient(app)
DATASETS_DIR = os.path.join(os.path.dirname(__file__), "..", "datasets")


def _load_evidence_map() -> dict:
    with open(os.path.join(DATASETS_DIR, "evidence.csv"), mode="r", encoding="utf-8") as f:
        return {row["evidence_id"]: row for row in csv.DictReader(f)}


class TestSubjectAwareEvidenceRetriever:
    """Isolated tests for technical tokenization, subject alignment, BM25/TF-IDF, and guards."""

    def setup_method(self) -> None:
        self.retriever = SubjectAwareEvidenceRetriever()
        self.verifier = VerificationService(retriever=self.retriever)

    def test_canonicalizes_complexity_notations_without_partial_overlap(self) -> None:
        tok_o1 = set(extract_semantic_tokens("Lookup runs in O(1) constant time."))
        tok_ologn = set(extract_semantic_tokens("Search takes O(log n) logarithmic time."))
        tok_onlogn = set(extract_semantic_tokens("MergeSort runs in O(n log n) time."))
        tok_on2 = set(extract_semantic_tokens("Bubble sort degrades to O(n^2) quadratic time."))
        tok_on = set(extract_semantic_tokens("Linear search takes O(n) time."))

        assert "complexity_o_1" in tok_o1 and "complexity_o_n_log_n" not in tok_o1
        assert "complexity_o_log_n" in tok_ologn and "complexity_o_n_log_n" not in tok_ologn
        assert "complexity_o_n_log_n" in tok_onlogn and "complexity_o_n" not in tok_onlogn
        assert "complexity_o_n2" in tok_on2 and "complexity_o_1" not in tok_on2
        assert "complexity_o_n" in tok_on and "complexity_o_n_log_n" not in tok_on
        assert "sorted" not in extract_semantic_tokens("Unsorted collection")
        assert "unsorted" in extract_semantic_tokens("Unsorted collection")

    def test_subject_extraction_distinguishes_primary_subject_from_predicate_objects(self) -> None:
        subj_dfs, entities_dfs = extract_subjects("Depth-First Search uses a FIFO queue to explore level by level.")
        assert subj_dfs == "depth_first_search"
        assert "queue" in entities_dfs

        subj_bfs, _ = extract_subjects("Breadth-First Search traverses a tree using a queue.")
        assert subj_bfs == "breadth_first_search"

        subj_lin, entities_lin = extract_subjects("Linear search finds elements in O(log n) time on unsorted arrays.")
        assert subj_lin == "linear_search"
        assert "array" in entities_lin

        # Unseen pre-verb algorithm name must not promote post-verb object 'queue' as primary subject
        subj_unseen, _ = extract_subjects("Dijkstra's algorithm executes FIFO queue sorting in O(1) time.")
        assert subj_unseen is None

    def test_correct_subject_retrieval_and_specificity(self) -> None:
        cases = [
            ("MergeSort has a worst-case time complexity of O(n log n).", "EVD_008"),
            ("Breadth-First Search uses a queue data structure.", "EVD_012"),
            ("Depth-First Search uses a stack or recursion.", "EVD_013"),
            ("Linear search inspects array elements sequentially.", "EVD_019"),
            ("Queues process elements according to First-In-First-Out ordering.", "EVD_004"),
            ("Pushing adds an item to the top of a stack, and popping removes the newest item.", "EVD_003"),
            ("Linked lists store data and pointers to neighboring nodes.", "EVD_006"),
        ]
        for claim, expected_ev in cases:
            matches = self.retriever.retrieve(claim, topic_id=None, top_k=3)
            assert matches, f"Expected matches for claim: {claim}"
            assert matches[0].evidence["evidence_id"] == expected_ev
            assert matches[0].subject_alignment >= 0.70

    def test_mergesort_vs_arrays_keyword_trap(self) -> None:
        claim = "MergeSort has an average time complexity of O(1) constant time."
        matches = self.retriever.retrieve(claim, topic_id=None, top_k=5)
        assert matches
        # Must retrieve MergeSort (EVD_008), NEVER Arrays (EVD_002)
        assert matches[0].evidence["evidence_id"] == "EVD_008"
        retrieved_ids = {m.evidence["evidence_id"] for m in matches}
        assert "EVD_002" not in retrieved_ids

        v_res = self.verifier.verify_claim(claim, topic_id=None)
        assert v_res.predicted_label == "CONTRADICTED"
        assert v_res.evidence[0].evidence_id == "EVD_008"

    def test_wrong_algorithm_or_structure_traps_suppressed(self) -> None:
        # 1. DFS vs BFS
        dfs_res = self.verifier.verify_claim("Depth-First Search uses a FIFO queue to explore level by level.")
        assert dfs_res.evidence[0].evidence_id == "EVD_013"
        assert dfs_res.predicted_label == "CONTRADICTED"

        # 2. Linear search vs Binary search
        lin_res = self.verifier.verify_claim("Linear search finds elements in O(log n) time on unsorted arrays.")
        assert lin_res.evidence[0].evidence_id == "EVD_019"
        assert lin_res.predicted_label != "SUPPORTED"

        # 3. Linked list vs Arrays
        ll_res = self.verifier.verify_claim("Linked lists store all nodes in contiguous physical memory addresses.")
        assert ll_res.evidence[0].evidence_id == "EVD_006"
        assert all(ev.evidence_id != "EVD_001" for ev in ll_res.evidence)

        # 4. Bubble sort vs Arrays
        bs_res = self.verifier.verify_claim("Bubble sort runs in O(1) constant time in the worst case.")
        assert bs_res.evidence[0].evidence_id == "EVD_015"
        assert all(ev.evidence_id != "EVD_002" for ev in bs_res.evidence)

    def test_sorted_vs_unsorted_and_queue_vs_stack_distinctions(self) -> None:
        bsearch_unsorted = self.verifier.verify_claim("Binary search algorithm works efficiently on unsorted random arrays.")
        assert bsearch_unsorted.evidence[0].evidence_id == "EVD_005"
        assert bsearch_unsorted.predicted_label == "CONTRADICTED"

        stack_fifo = self.verifier.verify_claim("A stack removes elements in First-In-First-Out order.")
        assert stack_fifo.evidence[0].evidence_id == "EVD_003"
        assert stack_fifo.predicted_label == "CONTRADICTED"

        queue_lifo = self.verifier.verify_claim("A queue pops the most recently inserted item first.")
        assert queue_lifo.evidence[0].evidence_id == "EVD_004"
        assert queue_lifo.predicted_label == "CONTRADICTED"

    def test_isolated_custom_corpus_similar_keywords_different_subjects(self) -> None:
        """Verify subject alignment generalizes to arbitrary synthetic corpora without CSV dependency."""
        synthetic_corpus = [
            {
                "evidence_id": "SYN_ARR",
                "topic_id": "TOPIC_A",
                "claim": "Arrays guarantee O(1) constant time direct lookup by offset.",
                "evidence_text": "Array indexing calculates element offsets in constant O(1) time.",
                "source_name": "Synthetic Textbook",
                "source_url": "",
                "source_type": "curriculum",
                "source_authority": "high",
            },
            {
                "evidence_id": "SYN_MS",
                "topic_id": "TOPIC_B",
                "claim": "MergeSort maintains O(n log n) worst-case sorting complexity.",
                "evidence_text": "MergeSort divides collections recursively with O(n log n) time complexity.",
                "source_name": "Synthetic Textbook",
                "source_url": "",
                "source_type": "curriculum",
                "source_authority": "high",
            },
        ]
        custom_retriever = SubjectAwareEvidenceRetriever(evidence_records=synthetic_corpus)
        matches = custom_retriever.retrieve("MergeSort performs direct O(1) constant time lookup.")
        assert len(matches) == 1
        assert matches[0].evidence["evidence_id"] == "SYN_MS"
        assert matches[0].subject_mismatch is False

    def test_related_subject_insufficient_evidence_not_falsely_supported(self) -> None:
        """Related subject with ungrounded factual predicates must classify INSUFFICIENT_EVIDENCE."""
        ungrounded_claims = [
            "SHA-256 cryptographic hash tables are mandatory in all relational database engines.",
            "Dynamic programming reduces cloud server electricity consumption by 35 percent.",
            "Tail-call recursion is automatically optimized to loops by the CPython interpreter.",
            "Red-black trees were first proposed in 1972 by Rudolf Bayer as symmetric binary B-trees.",
        ]
        for claim in ungrounded_claims:
            res = self.verifier.verify_claim(claim)
            assert res.predicted_label == "INSUFFICIENT_EVIDENCE", f"Falsely verified: {claim}"
            assert res.signals.support_score < 0.30

    def test_empty_inputs_and_empty_corpus_handling(self) -> None:
        assert self.retriever.retrieve("") == []
        assert self.retriever.retrieve("   ") == []

        empty_retriever = SubjectAwareEvidenceRetriever(evidence_records=[])
        assert empty_retriever.retrieve("A stack follows LIFO order.") == []

        empty_verifier = VerificationService(retriever=empty_retriever)
        res = empty_verifier.verify_claim("A stack follows LIFO order.")
        assert res.predicted_label == "INSUFFICIENT_EVIDENCE"
        assert res.evidence == []
        assert res.signals.evidence_count == 0
        assert res.signals.evidence_relevance_score == 0.0

    def test_deterministic_retrieval_and_provenance_integrity(self) -> None:
        ev_map = _load_evidence_map()
        claim = "Depth-First Search uses a stack or recursion."
        r1 = self.retriever.retrieve(claim, topic_id="TOPIC_011")
        r2 = self.retriever.retrieve(claim, topic_id="TOPIC_011")
        assert r1 == r2

        v_res = self.verifier.verify_claim(claim, topic_id="TOPIC_011")
        assert len(v_res.evidence) >= 1
        for item in v_res.evidence:
            row = ev_map[item.evidence_id]
            assert item.evidence_text == row["evidence_text"]
            assert item.source_name == row["source_name"]
            assert item.source_url == row["source_url"]
            assert item.source_authority == row["source_authority"]

    def test_expanded_corpus_paraphrased_claim_retrieval(self) -> None:
        cases = [
            ("No comparison sort can guarantee fewer than O(n log n) worst-case comparisons.", "EVD_087", None),
            ("Divide and conquer recursively reduces a problem and combines partial solutions.", "EVD_088", None),
            ("In 0/1 knapsack every item is either taken once or left out.", "EVD_089", None),
            ("A longest common subsequence does not need characters to be adjacent.", "EVD_090", None),
            ("Kruskal joins vertices by lowest-weight edges while preventing cycles.", "EVD_091", None),
            ("Prim grows a spanning tree from a start vertex using cut edges.", "EVD_092", None),
            ("Edmonds-Karp uses shortest residual augmenting paths for maximum flow.", "EVD_093", None),
            ("Hash functions turn keys into bounded integer bucket indices.", "EVD_094", None),
            ("Heapify transforms a list into a binary heap in linear time.", "EVD_096", "TOPIC_010"),
        ]

        top_k_hits = 0
        top_one_hits = 0
        for claim, expected_evidence_id, topic_id in cases:
            matches = self.retriever.retrieve(claim, topic_id=topic_id, top_k=3)
            retrieved_ids = [match.evidence["evidence_id"] for match in matches]
            if expected_evidence_id in retrieved_ids:
                top_k_hits += 1
            if retrieved_ids and retrieved_ids[0] == expected_evidence_id:
                top_one_hits += 1

        assert top_k_hits == len(cases)
        assert top_one_hits >= 8

    def test_api_compatibility_for_subject_trap_and_standard_endpoints(self) -> None:
        v_resp = client.post(
            "/verify",
            json={"claim": "MergeSort has an average time complexity of O(1) constant time."},
        )
        assert v_resp.status_code == 200
        v_data = v_resp.json()
        assert v_data["predicted_label"] == "CONTRADICTED"
        assert v_data["evidence"][0]["evidence_id"] == "EVD_008"

        v1_resp = client.post(
            "/api/v1/verify",
            json={"response_text": "Depth-First Search uses a FIFO queue to explore level by level."},
        )
        assert v1_resp.status_code == 200
        v1_data = v1_resp.json()
        assert v1_data["verdict"] in {"misleading", "fabricated"}
        assert v1_data["flagged_spans"][0]["label"] == "CONTRADICTED"
        assert v1_data["flagged_spans"][0]["evidence"][0]["evidence_id"] == "EVD_013"

        ts_resp = client.post(
            "/trustscore",
            json={
                "content_id": "CNT_004",
                "claims": ["MergeSort has a worst-case time complexity of O(n log n)."],
            },
        )
        assert ts_resp.status_code == 200
        ts_data = ts_resp.json()
        assert ts_data["trust_score"] >= 70.0
        assert ts_data["claim_results"][0]["evidence"][0]["evidence_id"] == "EVD_008"

    def test_canonicalize_technical_text_deterministic_and_clean(self) -> None:
        c1 = canonicalize_technical_text("  MergeSort vs. O(n log n) in BSTs! ")
        c2 = canonicalize_technical_text("  mergesort vs. o(n log n) in bsts! ")
        assert c1 == c2
        assert "merge_sort" in c1
        assert "complexity_o_n_log_n" in c1
        assert "binary_search_tree" in c1

    def test_retriever_anti_data_leakage(self) -> None:
        import backend.services.evidence_retriever as mod
        src = inspect.getsource(mod)
        if '"""' in src:
            src = src.split('"""', 2)[-1]
        assert "verification_benchmark" not in src
        assert "expected_label" not in src

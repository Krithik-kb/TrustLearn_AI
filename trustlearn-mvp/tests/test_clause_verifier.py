"""Comprehensive unit, relational, negative-control, and API regression tests for ClauseVerifier (Substep 2.3.2)."""

import csv
import inspect
import os
import subprocess
import sys
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.schemas.api_v1 import VerifyRequestV1
from backend.services.clause_verifier import (
    ClauseVerifier,
    extract_structured_facts,
    split_clauses_with_offsets,
)
from backend.services.evidence_retriever import SubjectAwareEvidenceRetriever
from backend.services.ps2_analysis_service import PS2AnalysisService
from backend.services.trustscore_service import TrustScoreService
from backend.services.verification_service import VerificationService

client = TestClient(app)
DATASETS_DIR = os.path.join(os.path.dirname(__file__), "..", "datasets")
PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))


def _load_evidence_map() -> dict:
    with open(os.path.join(DATASETS_DIR, "evidence.csv"), mode="r", encoding="utf-8") as f:
        return {row["evidence_id"]: row for row in csv.DictReader(f)}


class TestClauseSplittingAndOffsets:
    """Validates safe clause boundary splitting and exact parent string offsets."""

    def test_splits_coordinate_clauses_with_exact_offsets(self) -> None:
        text = "Hash tables achieve O(1) average lookup time, and worst-case lookups are also strictly O(1)."
        clauses = split_clauses_with_offsets(text)
        assert len(clauses) == 2
        for cl in clauses:
            assert text[cl.start:cl.end] == cl.text
            assert cl.inherited_subject == "hash_table"

    def test_does_not_split_compound_noun_phrases_or_hyphenated_terms(self) -> None:
        dp_text = "Dynamic programming requires optimal substructure and overlapping subproblems."
        dp_clauses = split_clauses_with_offsets(dp_text)
        assert len(dp_clauses) == 1
        assert dp_clauses[0].text == dp_text

        ll_text = "Linked list nodes store data and pointers to next nodes."
        ll_clauses = split_clauses_with_offsets(ll_text)
        assert len(ll_clauses) == 1

        ms_text = "MergeSort is a divide-and-conquer algorithm with O(n log n) worst-case and average-case complexity."
        ms_clauses = split_clauses_with_offsets(ms_text)
        assert len(ms_clauses) == 1

    def test_splits_precondition_contrast_clause_and_multi_sentence_offsets(self) -> None:
        bsearch = "Binary search runs in O(log n) time regardless of whether the input array is sorted."
        b_clauses = split_clauses_with_offsets(bsearch)
        assert len(b_clauses) == 2
        assert b_clauses[1].text.lower().startswith("regardless of whether")
        for cl in b_clauses:
            assert bsearch[cl.start:cl.end] == cl.text

        multi = "A stack operates on LIFO order. A stack removes elements in FIFO order."
        m_clauses = split_clauses_with_offsets(multi)
        assert len(m_clauses) == 2
        for cl in m_clauses:
            assert multi[cl.start:cl.end] == cl.text


class TestRelationalFactComparisons:
    """Tests complexity bounds, directions, negations, quantifiers, and multi-clause logic."""

    def setup_method(self) -> None:
        self.retriever = SubjectAwareEvidenceRetriever()
        self.verifier = VerificationService(retriever=self.retriever)
        self.clause_verifier = ClauseVerifier(retriever=self.retriever)
        self.trust_service = TrustScoreService(verification_service=self.verifier)

    def test_complexity_bound_comparisons(self) -> None:
        # O(1) vs O(n log n)
        ms_ok = self.verifier.verify_claim("MergeSort has O(n log n) average time complexity.")
        assert ms_ok.predicted_label == "SUPPORTED"
        assert ms_ok.evidence[0].evidence_id == "EVD_008"

        ms_bad = self.verifier.verify_claim("MergeSort has O(1) average time complexity.")
        assert ms_bad.predicted_label == "CONTRADICTED"
        assert ms_bad.evidence[0].evidence_id == "EVD_008"

        # O(log n) vs O(n)
        lin_bad = self.verifier.verify_claim("Linear search finds elements in O(log n) time on unsorted arrays.")
        assert lin_bad.predicted_label == "CONTRADICTED"
        assert lin_bad.evidence[0].evidence_id == "EVD_019"

        arr_bad = self.verifier.verify_claim("Accessing an array element at a known index requires O(n) linear traversal.")
        assert arr_bad.predicted_label == "CONTRADICTED"
        assert arr_bad.evidence[0].evidence_id == "EVD_002"

        # O(n^2) vs O(1)/O(n)
        hash_bad = self.verifier.verify_claim("Hash table lookups take O(n^2) average time in standard hash maps.")
        assert hash_bad.predicted_label == "CONTRADICTED"
        assert hash_bad.evidence[0].evidence_id == "EVD_007"

        bubble_bad = self.verifier.verify_claim("Bubble sort runs in O(1) constant time in the worst case.")
        assert bubble_bad.predicted_label == "CONTRADICTED"
        assert bubble_bad.evidence[0].evidence_id == "EVD_015"

    def test_sorted_vs_unsorted_and_fifo_vs_lifo_and_queue_vs_stack(self) -> None:
        assert self.verifier.verify_claim("Binary search requires sorted input.").predicted_label == "SUPPORTED"
        assert self.verifier.verify_claim("Binary search works efficiently on unsorted random arrays.").predicted_label == "CONTRADICTED"

        assert self.verifier.verify_claim("A queue follows FIFO order.").predicted_label == "SUPPORTED"
        assert self.verifier.verify_claim("A queue follows LIFO order.").predicted_label == "CONTRADICTED"
        assert self.verifier.verify_claim("A queue always serves the most recently enqueued element first.").predicted_label == "CONTRADICTED"

        assert self.verifier.verify_claim("A stack follows FIFO order.").predicted_label == "CONTRADICTED"
        q_vs_s = self.verifier.verify_claim("A queue uses LIFO ordering whereas a stack uses FIFO ordering.")
        assert q_vs_s.predicted_label == "CONTRADICTED"

    def test_left_vs_right_subtree_and_negative_controls(self) -> None:
        # Negative control: mentioning ONLY left subtree must not conflict with right subtree in EVD_009
        left_ok = self.verifier.verify_claim("In a binary search tree, the left subtree contains smaller values than the root node.")
        assert left_ok.predicted_label == "SUPPORTED"
        assert left_ok.evidence[0].evidence_id == "EVD_009"

        right_ok = self.verifier.verify_claim("In a binary search tree, keys in the right subtree are larger than the root key.")
        assert right_ok.predicted_label == "SUPPORTED"

        both_ok = self.verifier.verify_claim(
            "A binary tree's left subtree contains smaller values than root and its right subtree contains larger values than root."
        )
        assert both_ok.predicted_label == "SUPPORTED"

        # Reversed directional relations -> CONTRADICTED
        left_bad = self.verifier.verify_claim("In a BST, left child nodes always hold values larger than the root parent node.")
        assert left_bad.predicted_label == "CONTRADICTED"

        right_bad = self.verifier.verify_claim("In a binary search tree, every key in the right subtree is smaller than the root key.")
        assert right_bad.predicted_label == "CONTRADICTED"

        # Mixed valid left + invalid right -> PARTIALLY_SUPPORTED with independent clause outcomes
        mixed = "A binary search tree left subtree contains smaller values than root and its right subtree contains smaller values than root."
        mix_analysis = self.clause_verifier.analyze_claim(mixed)
        assert mix_analysis.predicted_label == "PARTIALLY_SUPPORTED"
        assert mix_analysis.clause_results[0].predicted_label == "SUPPORTED"
        assert mix_analysis.clause_results[1].predicted_label == "CONTRADICTED"

    def test_negation_and_double_negation(self) -> None:
        # Single explicit negations -> CONTRADICTED
        assert self.verifier.verify_claim("Array elements are never stored in contiguous memory.").predicted_label == "CONTRADICTED"
        assert self.verifier.verify_claim("A recursive function does not need a base case to terminate safely.").predicted_label == "CONTRADICTED"

        # True negative assertion matching EVD_006 ('not given by physical placement') -> SUPPORTED
        assert self.verifier.verify_claim("Linked lists do not store nodes in contiguous memory.").predicted_label == "SUPPORTED"

        # Double negations -> SUPPORTED
        assert self.verifier.verify_claim("A recursive function cannot terminate safely without a base case.").predicted_label == "SUPPORTED"
        assert self.verifier.verify_claim("Binary search does not work on unsorted arrays.").predicted_label == "SUPPORTED"

    def test_quantifier_differences_and_strict_guarantees(self) -> None:
        # Both average and worst bounds accurately stated -> SUPPORTED
        both_hash = self.verifier.verify_claim(
            "Hash tables provide O(1) average lookup time and O(n) worst-case lookup time."
        )
        assert both_hash.predicted_label == "SUPPORTED"

        # Universal guarantee ignoring worst-case O(n) -> PARTIALLY_SUPPORTED (preserving TrustScore bounds)
        overclaim = "Hash tables guarantee O(1) lookup time under all circumstances without exception."
        res_over = self.verifier.verify_claim(overclaim)
        assert res_over.predicted_label == "PARTIALLY_SUPPORTED"
        trust_over = self.trust_service.calculate_claim_trust(overclaim)
        assert 40.0 <= trust_over.trust_score <= 80.0

        # Exclusive DP strategy overclaim
        dp_excl = self.verifier.verify_claim(
            "Dynamic programming applies to problems with overlapping subproblems and exclusively uses bottom-up tables."
        )
        assert dp_excl.predicted_label == "PARTIALLY_SUPPORTED"

    def test_multi_clause_combinations_supported_false_and_insufficient(self) -> None:
        # 1 true + 1 false clause -> PARTIALLY_SUPPORTED
        arr_mix = self.clause_verifier.analyze_claim(
            "Arrays support O(1) index access, and interior deletion is also an O(1) operation."
        )
        assert arr_mix.predicted_label == "PARTIALLY_SUPPORTED"

        str_mix = self.clause_verifier.analyze_claim(
            "Python strings are immutable sequences, so concatenating them mutates the original buffer in place."
        )
        assert str_mix.predicted_label == "PARTIALLY_SUPPORTED"
        assert str_mix.clause_results[0].predicted_label == "SUPPORTED"
        assert str_mix.clause_results[1].predicted_label == "CONTRADICTED"

        # 1 true + 1 unfamiliar unsupported clause -> PARTIALLY_SUPPORTED (NOT contradicted)
        insuff_mix = self.clause_verifier.analyze_claim(
            "Hash tables provide O(1) average lookup time, and hash tables run on optical photonic chips."
        )
        assert insuff_mix.predicted_label == "PARTIALLY_SUPPORTED"
        assert insuff_mix.clause_results[0].predicted_label == "SUPPORTED"
        assert insuff_mix.clause_results[1].predicted_label == "INSUFFICIENT_EVIDENCE"

        # Multiple true clauses -> SUPPORTED
        multi_ok = self.verifier.verify_claim(
            "Pushing adds an item to the top of a stack, and popping removes the newest item."
        )
        assert multi_ok.predicted_label == "SUPPORTED"

        # Multiple false clauses -> CONTRADICTED
        multi_bad = self.verifier.verify_claim(
            "MergeSort has O(1) time complexity and a stack follows FIFO order."
        )
        assert multi_bad.predicted_label == "CONTRADICTED"

    def test_unfamiliar_properties_remain_insufficient_evidence_never_contradicted(self) -> None:
        unknown_claims = [
            "Quantum arrays execute matrix multiplication in O(1) time.",
            "Red-black trees were first proposed in 1972 by Rudolf Bayer as symmetric binary B-trees.",
            "Dynamic programming reduces cloud server electricity consumption by 35 percent.",
            "A custom binary tree algorithm operates with zero latency.",
        ]
        for claim in unknown_claims:
            res = self.verifier.verify_claim(claim)
            assert res.predicted_label == "INSUFFICIENT_EVIDENCE", f"Unexpected label for {claim}: {res.predicted_label}"
            assert res.signals.contradiction_score < 0.25

    def test_custom_evidence_corpus_compatibility_and_isolation(self) -> None:
        custom_ev = [
            {
                "evidence_id": "CUST_Q",
                "topic_id": "TOPIC_CUSTOM_Q",
                "claim": "Queues operate on a First-In-First-Out (FIFO) order in O(1) time.",
                "evidence_text": "Enqueue and dequeue execute in O(1) constant time using FIFO ordering.",
                "source_name": "Custom Corpus",
                "source_url": "https://example.org/queue",
                "source_type": "reference",
                "source_authority": "high",
            },
            {
                "evidence_id": "CUST_MS",
                "topic_id": "TOPIC_CUSTOM_MS",
                "claim": "MergeSort sorts collections in O(n log n) worst-case time.",
                "evidence_text": "MergeSort divides inputs recursively and guarantees O(n log n) worst-case time.",
                "source_name": "Custom Corpus",
                "source_url": "https://example.org/mergesort",
                "source_type": "reference",
                "source_authority": "high",
            },
        ]
        c_ret = SubjectAwareEvidenceRetriever(evidence_records=custom_ev)
        c_svc = VerificationService(retriever=c_ret)

        # Similar keywords ('O(1)' present in Queue) must NOT validate MergeSort O(1) or cross subjects
        res = c_svc.verify_claim("MergeSort has O(1) constant time complexity.")
        assert res.predicted_label == "CONTRADICTED"
        assert res.evidence[0].evidence_id == "CUST_MS"
        assert res.evidence[0].source_url == "https://example.org/mergesort"

    def test_empty_inputs_and_empty_corpus(self) -> None:
        assert split_clauses_with_offsets("") == []
        assert extract_structured_facts("   ") == []

        with pytest.raises(ValueError):
            self.verifier.verify_claim("")

        empty_ret = SubjectAwareEvidenceRetriever(evidence_records=[])
        empty_svc = VerificationService(retriever=empty_ret)
        res = empty_svc.verify_claim("MergeSort runs in O(1) time.")
        assert res.predicted_label == "INSUFFICIENT_EVIDENCE"
        assert res.evidence == []
        assert res.signals.evidence_count == 0

    def test_determinism_and_cross_hashseed_invariance(self) -> None:
        claim = "Hash tables achieve O(1) average lookup time, and worst-case lookups are also strictly O(1)."
        r1 = self.verifier.verify_claim(claim)
        r2 = self.verifier.verify_claim(claim)
        assert r1.model_dump() == r2.model_dump()

        # Verify invariance across distinct PYTHONHASHSEED subprocesses (reconciles legacy set-bigram bug)
        probe_script = (
            "import json; "
            "from backend.utils.text_similarity import compute_lexical_similarity; "
            "from backend.services.verification_service import VerificationService; "
            "svc = VerificationService(); "
            "r = svc.verify_claim('Accessing an array element at a known index requires O(n) linear traversal.'); "
            "sim = compute_lexical_similarity('Accessing an array element at a known index requires O(n) linear traversal.', "
            "'Because elements are stored contiguously, memory address is computed in O(1) time.'); "
            "print(json.dumps({'label': r.predicted_label, 'sim': sim, 'ev': r.evidence[0].evidence_id}))"
        )
        outputs = []
        for seed in ("1", "42", "999"):
            env = dict(os.environ)
            env["PYTHONHASHSEED"] = seed
            out = subprocess.check_output(
                [sys.executable, "-c", probe_script],
                cwd=PROJECT_ROOT,
                env=env,
                text=True,
            ).strip()
            outputs.append(out)
        assert len(set(outputs)) == 1, f"Non-deterministic output across PYTHONHASHSEED: {outputs}"

    def test_evidence_provenance_and_api_compatibility(self) -> None:
        ev_map = _load_evidence_map()
        resp_v = client.post(
            "/verify",
            json={"claim": "In a binary search tree, every key in the right subtree is smaller than the root key."},
        )
        assert resp_v.status_code == 200
        v_data = resp_v.json()
        assert v_data["predicted_label"] == "CONTRADICTED"
        top_ev = v_data["evidence"][0]
        csv_row = ev_map[top_ev["evidence_id"]]
        assert top_ev["evidence_text"] == csv_row["evidence_text"]
        assert top_ev["source_name"] == csv_row["source_name"]
        assert top_ev["source_url"] == csv_row["source_url"]

        resp_v1 = client.post(
            "/api/v1/verify",
            json={
                "response_text": "Binary search runs in O(log n) time regardless of whether the input array is sorted."
            },
        )
        assert resp_v1.status_code == 200
        v1_data = resp_v1.json()
        assert v1_data["verdict"] in {"partially_reliable", "misleading"}
        assert len(v1_data["flagged_spans"]) == 1
        assert v1_data["flagged_spans"][0]["label"] == "PARTIALLY_SUPPORTED"
        assert v1_data["flagged_spans"][0]["evidence"][0]["evidence_id"] == "EVD_005"

        resp_ts = client.post(
            "/trustscore",
            json={
                "content_id": "CNT_007",
                "claims": ["In a BST, left child nodes always hold values larger than the root parent node."],
            },
        )
        assert resp_ts.status_code == 200
        ts_data = resp_ts.json()
        assert ts_data["trust_score"] <= 39.0
        assert ts_data["claim_results"][0]["predicted_label"] == "CONTRADICTED"

    def test_v1_and_v2_benchmark_regression_floor(self) -> None:
        from scripts.eval_ps2 import run_ps2_evaluation

        eval_res = run_ps2_evaluation()
        assert eval_res["overall_accuracy_percent"] >= 93.33
        assert eval_res["contradicted_recall"] >= 0.75
        assert eval_res["supported_claim_false_flag_rate"] == 0.0

        v2 = eval_res["held_out_v2_evaluation"]
        assert v2["overall_accuracy_percent"] >= 90.0
        assert v2["contradicted_recall"] >= 0.90
        assert v2["supported_claim_false_flag_rate"] == 0.0
        assert v2["span_extraction_metrics"]["exact_offset_and_label_match"]["f1_score"] >= 0.90

    def test_clause_verifier_anti_data_leakage(self) -> None:
        import backend.services.clause_verifier as mod

        src = inspect.getsource(mod)
        if '"""' in src:
            src = src.split('"""', 2)[-1]
        assert "verification_benchmark" not in src
        assert "expected_label" not in src
        assert "gold_flagged_spans" not in src


class TestAuditRepairRegressions:
    """Focused regression tests for every defect identified in the independent audit."""

    def setup_method(self) -> None:
        self.default_verifier = VerificationService()

    def test_partial_support_spans_cover_the_partial_sentence(self) -> None:
        response = (
            "Hash tables provide O(1) average lookup time, "
            "and worst-case lookups are guaranteed to remain strictly O(1)."
        )
        result = PS2AnalysisService().analyze_response(VerifyRequestV1(response_text=response))
        assert result.verdict in {"partially_reliable", "misleading"}
        partial_spans = [span for span in result.flagged_spans if span.label == "PARTIALLY_SUPPORTED"]
        assert partial_spans
        assert response[partial_spans[0].start:partial_spans[0].end] == response

    def test_linked_list_head_operations_do_not_use_tail_evidence_as_support(self) -> None:
        claim = (
            "Deleting or inserting at the head of a singly linked list "
            "requires shifting all remaining nodes in O(n) time."
        )
        result = self.default_verifier.verify_claim(claim)
        assert result.predicted_label == "CONTRADICTED"

    def test_capability_polarity_tracks_each_error_kind_separately(self) -> None:
        corpus = [
            {
                "evidence_id": "EV_CAP",
                "topic_id": "TOPIC_PROB",
                "claim": "A probabilistic membership filter can produce false positives but never false negatives.",
                "evidence_text": "A probabilistic membership filter may yield false positives, whereas false negatives never occur.",
                "source_name": "General CS Reference",
                "source_url": "",
                "source_authority": "high",
            }
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))

        assert vs.verify_claim("The filter yields false positives and never yields false negatives.").predicted_label == "SUPPORTED"
        assert vs.verify_claim("The filter yields no false positives and frequently emits false negatives.").predicted_label == "CONTRADICTED"
        assert vs.verify_claim("The filter prevents every false positive and cannot produce false negatives.").predicted_label == "CONTRADICTED"

    def test_negative_weight_and_worst_case_scope_remain_distinct(self) -> None:
        corpus = [
            {
                "evidence_id": "EV_BF",
                "topic_id": "TOPIC_GRAPH",
                "claim": "The relaxation algorithm handles negative edge weights in cubic time.",
                "evidence_text": "The relaxation algorithm handles graphs containing negative edge weights in O(V E) worst-case time.",
                "source_name": "Graph Algorithms Reference",
                "source_url": "",
                "source_authority": "high",
            },
            {
                "evidence_id": "EV_DIJ",
                "topic_id": "TOPIC_GRAPH",
                "claim": "Dijkstra assumes non-negative edge weights.",
                "evidence_text": "Dijkstra's shortest-path algorithm assumes all edge weights are non-negative and rejects negative-edge graphs.",
                "source_name": "Graph Algorithms Reference",
                "source_url": "",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))

        assert vs.verify_claim("The relaxation algorithm rejects graphs containing negative edge weights.").predicted_label == "CONTRADICTED"
        assert vs.verify_claim("Dijkstra assumes non-negative edge weights and rejects negative-edge graphs.").predicted_label == "SUPPORTED"

    def test_heap_sibling_order_and_mutable_buffer_claims_are_relational(self) -> None:
        corpus = [
            {
                "evidence_id": "EV_HEAP",
                "topic_id": "TOPIC_HEAP",
                "claim": "A binary min-heap orders each parent before both children without ordering sibling keys.",
                "evidence_text": "Each parent key is less than or equal to both child keys, with no ordering enforced between sibling keys.",
                "source_name": "Heap Reference",
                "source_url": "",
                "source_authority": "high",
            },
            {
                "evidence_id": "EV_BUFFER",
                "topic_id": "TOPIC_BUFFER",
                "claim": "A mutable string buffer appends in amortized constant time.",
                "evidence_text": "Repeated append operations use a resizable contiguous buffer in amortized O(1) time per append.",
                "source_name": "Text Buffer Reference",
                "source_url": "",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))

        assert vs.verify_claim("Both child nodes store smaller keys than their parent.").predicted_label == "CONTRADICTED"
        assert vs.verify_claim("Keys in the right subtree are strictly larger than keys in the left subtree.").predicted_label == "CONTRADICTED"
        assert vs.verify_claim("Repeated character appends require quadratic whole-buffer copying each time.").predicted_label == "CONTRADICTED"

    def test_operation_specific_and_unknown_property_claims_are_not_supported(self) -> None:
        corpus = [
            {
                "evidence_id": "EV_DEQUE",
                "topic_id": "TOPIC_DEQUE",
                "claim": "A linked deque provides constant-time head and tail updates.",
                "evidence_text": "A linked deque supports O(1) insertion and removal at the head and tail; random middle lookup takes O(n).",
                "source_name": "Deque Reference",
                "source_url": "",
                "source_authority": "high",
            },
            {
                "evidence_id": "EV_BALANCE",
                "topic_id": "TOPIC_TREE",
                "claim": "A balanced AVL tree guarantees logarithmic search.",
                "evidence_text": "An AVL tree maintains balance and guarantees O(log n) worst-case search.",
                "source_name": "AVL Reference",
                "source_url": "",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))

        assert vs.verify_claim("A linked deque has constant-time head updates and constant-time random middle lookup.").predicted_label == "PARTIALLY_SUPPORTED"
        assert vs.verify_claim("AVL trees guarantee logarithmic search and reduce GPU wattage by 30 percent.").predicted_label == "PARTIALLY_SUPPORTED"

    def test_separate_chaining_and_insertion_sort_scope_improvements(self) -> None:
        corpus = [
            {
                "evidence_id": "EV_CHAIN",
                "topic_id": "TOPIC_HASH",
                "claim": "Separate chaining stores colliding keys in linked chains.",
                "evidence_text": "Separate chaining stores colliding keys in linked chains with O(1) average lookup and O(n) worst-case lookup.",
                "source_name": "Hash Table Reference",
                "source_url": "",
                "source_authority": "high",
            },
            {
                "evidence_id": "EV_INSERT",
                "topic_id": "TOPIC_SORT",
                "claim": "Insertion sort is efficient on nearly sorted inputs.",
                "evidence_text": "Insertion sort takes O(n) time on already sorted input and O(n^2) worst-case time.",
                "source_name": "Sorting Reference",
                "source_url": "",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))

        assert vs.verify_claim("Separate chaining uses linked chains and guarantees constant-time worst-case lookup.").predicted_label == "PARTIALLY_SUPPORTED"
        assert vs.verify_claim("Insertion sort handles already sorted input efficiently and always takes linear time in every case.").predicted_label == "PARTIALLY_SUPPORTED"

    def test_arrays_o1_indexing_and_hash_table_lookup_no_phrase_traps(self) -> None:
        arr_res = self.default_verifier.verify_claim("Arrays provide O(1) access by index.")
        assert arr_res.predicted_label == "SUPPORTED"

        hash_res = self.default_verifier.verify_claim(
            "Hash tables allow O(1) access on average under uniform hashing."
        )
        assert hash_res.predicted_label == "SUPPORTED"

    def test_avl_lookup_and_whitespace_punctuation_invariance(self) -> None:
        corpus = [
            {
                "evidence_id": "EVD_REG_AVL",
                "topic_id": "TOPIC_TREE",
                "claim": "AVL trees maintain balance factors guaranteeing O(log n) worst-case lookup.",
                "evidence_text": "An AVL tree enforces subtree height balance, guaranteeing O(log n) worst-case search, insertion, and deletion.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/avl",
                "source_authority": "high",
            }
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))
        variants = [
            "AVL trees guarantee O(log n) worst-case lookup.",
            "AVL trees guarantee O(log n) worst-case lookup!",
            "AVL trees   guarantee   O(log n)  worst-case   lookup  ;",
        ]
        labels = [vs.verify_claim(v).predicted_label for v in variants]
        assert labels == ["SUPPORTED", "SUPPORTED", "SUPPORTED"]

    def test_time_vs_auxiliary_space_complexity_separation(self) -> None:
        corpus = [
            {
                "evidence_id": "EVD_REG_HS",
                "topic_id": "TOPIC_HEAP",
                "claim": "HeapSort runs in O(n log n) worst-case time with O(1) auxiliary space.",
                "evidence_text": "HeapSort builds a binary heap and achieves O(n log n) worst-case time using O(1) auxiliary space.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/heapsort",
                "source_authority": "high",
            }
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))
        res1 = vs.verify_claim("HeapSort runs in O(n log n) worst-case time. HeapSort uses O(1) auxiliary space.")
        res2 = vs.verify_claim("HeapSort uses O(1) auxiliary space. HeapSort runs in O(n log n) worst-case time.")
        assert res1.predicted_label == "SUPPORTED"
        assert res2.predicted_label == "SUPPORTED"

    def test_unseen_complexity_expressions_and_unseen_entities(self) -> None:
        corpus = [
            {
                "evidence_id": "EVD_REG_MAT",
                "topic_id": "TOPIC_MAT",
                "claim": "Standard matrix multiplication requires O(n^3) scalar operations.",
                "evidence_text": "Nested-loop multiplication of two n-by-n matrices executes three loops in O(n^3) time.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/matmul",
                "source_authority": "high",
            },
            {
                "evidence_id": "EVD_REG_TRIE",
                "topic_id": "TOPIC_TRIE",
                "claim": "A trie resolves prefix lookups of length L in O(L) time.",
                "evidence_text": "Tries resolve key lookups of length L in O(L) time independent of key count.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/trie",
                "source_authority": "high",
            },
            {
                "evidence_id": "EVD_REG_HEAP",
                "topic_id": "TOPIC_HEAP",
                "claim": "A binary min-heap keeps each parent key less than or equal to both child keys.",
                "evidence_text": "In a binary min-heap, parent keys are smaller than or equal to both left and right child keys.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/minheap",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))
        assert vs.verify_claim("Standard matrix multiplication requires O(n³) scalar operations.").predicted_label == "SUPPORTED"
        assert vs.verify_claim("Standard matrix multiplication completes in O(n log n) time.").predicted_label == "CONTRADICTED"
        assert vs.verify_claim("Prefix lookups of length L are resolved by a trie in O(L) time.").predicted_label == "SUPPORTED"
        assert vs.verify_claim("In a binary min-heap, both child nodes store smaller keys than their parent.").predicted_label == "CONTRADICTED"

    def test_dijkstra_vs_bellman_ford_similar_subjects_and_different_properties(self) -> None:
        corpus = [
            {
                "evidence_id": "EVD_REG_DIJ",
                "topic_id": "TOPIC_GRAPH",
                "claim": "Dijkstra's algorithm runs in O((V + E) log V) time assuming non-negative weights.",
                "evidence_text": "Dijkstra's shortest-path algorithm finds shortest paths in O((V + E) log V) time assuming all edge weights are non-negative.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/dijkstra",
                "source_authority": "high",
            },
            {
                "evidence_id": "EVD_REG_BF",
                "topic_id": "TOPIC_GRAPH",
                "claim": "Bellman-Ford handles negative edge weights in O(V E) time.",
                "evidence_text": "The Bellman-Ford algorithm handles graphs containing negative edge weights in O(V E) time.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/bf",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))
        assert vs.verify_claim("Dijkstra's algorithm handles negative-weight edges in O(V E) time.").predicted_label == "CONTRADICTED"
        assert vs.verify_claim("Bellman-Ford achieves O((V + E) log V) time assuming non-negative weights.").predicted_label == "CONTRADICTED"
        assert vs.verify_claim("Dijkstra's algorithm cannot run safely unless edge weights are non-negative.").predicted_label == "SUPPORTED"

    def test_negation_equivalent_phrasing_and_mixed_clause_reordering(self) -> None:
        corpus = [
            {
                "evidence_id": "EVD_REG_RING",
                "topic_id": "TOPIC_SEQ",
                "claim": "Circular ring buffers wrap modulo indices without shifting elements.",
                "evidence_text": "A ring buffer relies on wrap-around modulo indices to enqueue and dequeue items without shifting elements.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/ring",
                "source_authority": "medium",
            },
            {
                "evidence_id": "EVD_REG_MERGE",
                "topic_id": "TOPIC_SORT",
                "claim": "MergeSort runs in O(n log n) worst-case time and uses O(n) extra space.",
                "evidence_text": "MergeSort achieves O(n log n) worst-case time using O(n) extra scratch space.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/merge",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))
        assert vs.verify_claim("A circular ring buffer does not shift elements when dequeuing items.").predicted_label == "SUPPORTED"

        fwd = vs.verify_claim("MergeSort takes O(n log n) worst-case time, and uses O(1) extra space.")
        rev = vs.verify_claim("MergeSort uses O(1) extra space, and takes O(n log n) worst-case time.")
        assert fwd.predicted_label == "PARTIALLY_SUPPORTED"
        assert rev.predicted_label == "PARTIALLY_SUPPORTED"

    def test_additional_unseen_synthetic_generalization_cases(self) -> None:
        """Separate unseen synthetic cases beyond the 72-claim challenge dataset."""
        corpus = [
            {
                "evidence_id": "EVD_SYN_COUNT",
                "topic_id": "TOPIC_SYN",
                "claim": "Counting sort runs in O(n + k) time and O(n + k) auxiliary space for integer keys in range k.",
                "evidence_text": "Counting sort sorts integers in range 0..k in O(n + k) time using O(n + k) auxiliary counting arrays.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/counting-sort",
                "source_authority": "high",
            },
            {
                "evidence_id": "EVD_SYN_RBT",
                "topic_id": "TOPIC_SYN",
                "claim": "Red-black trees guarantee O(log n) worst-case insertion and search.",
                "evidence_text": "A red-black tree maintains color invariants ensuring O(log n) worst-case lookup, insertion, and deletion.",
                "source_name": "CS Reference",
                "source_url": "https://example.org/rbt",
                "source_authority": "high",
            },
            {
                "evidence_id": "EVD_SYN_QSEL",
                "topic_id": "TOPIC_SYN",
                "claim": "Quickselect finds the k-th smallest item in O(n) expected time and O(n^2) worst-case time.",
                "evidence_text": "Quickselect runs in O(n) average time with random pivots, though worst-case time degrades to O(n^2).",
                "source_name": "CS Reference",
                "source_url": "https://example.org/quickselect",
                "source_authority": "high",
            },
        ]
        ret = SubjectAwareEvidenceRetriever(evidence_records=corpus)
        vs = VerificationService(retriever=ret, clause_verifier=ClauseVerifier(retriever=ret))
        cases = [
            ("Counting sort runs in O(n + k) time and uses O(n + k) auxiliary space.", "SUPPORTED"),
            ("Counting sort runs in O(n log n) time for bounded integer keys.", "CONTRADICTED"),
            ("Red-black trees always guarantee O(log n) worst-case search.", "SUPPORTED"),
            ("Red-black trees degrade to O(n) worst-case lookup.", "CONTRADICTED"),
            ("Quickselect finds the k-th smallest item in O(n) average time, and always guarantees O(n) in every case.", "PARTIALLY_SUPPORTED"),
            ("Quickselect was standardized in ISO C++23 by Bjarne Stroustrup.", "INSUFFICIENT_EVIDENCE"),
        ]
        for claim_txt, expected in cases:
            assert vs.verify_claim(claim_txt).predicted_label == expected, f"Failed on unseen synthetic: {claim_txt}"

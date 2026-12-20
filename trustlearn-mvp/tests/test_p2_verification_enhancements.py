"""Independent regression tests for Phase P2: PS-2 AI Reliability Verification Enhancements (Gaps 1-7)."""

import pytest

from backend.schemas.api_v1 import VerifyRequestV1
from backend.schemas.verification import EvidenceItem, VerificationResponse, VerificationSignals
from backend.services.evidence_sufficiency_service import EvidenceSufficiencyEvaluator
from backend.services.internal_contradiction_service import InternalContradictionDetector
from backend.services.ps2_analysis_service import PS2AnalysisService, RELIABILITY_PROVISIONAL_WEIGHTS
from backend.services.response_analyzer import ResponseAnalyzer
from scripts.eval_ps2 import compute_calibration_metrics, evaluate_p2_capabilities


def test_gap1_evidence_coverage_separates_opinions_and_factual_correctness() -> None:
    service = PS2AnalysisService()

    # Opinion + supported fact: opinion is NOT counted as an unsupported factual claim
    res_mixed = service.analyze_response(
        VerifyRequestV1(
            response_text=(
                "In my opinion, stacks are elegant data structures. "
                "A stack operates on a Last-In-First-Out (LIFO) order."
            )
        )
    )
    cov = res_mixed.evidence_coverage
    assert cov is not None
    assert cov.verifiable_factual_claims == 1
    assert cov.non_factual_statements == 1
    assert cov.supported_claims == 1
    assert cov.evidence_coverage_percent == 100.0
    assert cov.factual_correctness_percent == 100.0
    assert res_mixed.verdict == "trustworthy"

    # Opinion-only response handles zero verifiable factual claims safely
    res_opinion = service.analyze_response(
        VerifyRequestV1(response_text="In my opinion, recursion feels intuitive.")
    )
    assert res_opinion.evidence_coverage is not None
    assert res_opinion.evidence_coverage.verifiable_factual_claims == 0
    assert res_opinion.evidence_coverage.non_factual_statements == 1

    # Contradicted claim can still have high evidence coverage (evidence exists) while correctness is 0%
    res_contra = service.analyze_response(
        VerifyRequestV1(response_text="A stack operates on a First-In-First-Out (FIFO) order.")
    )
    assert res_contra.evidence_coverage is not None
    assert res_contra.evidence_coverage.evidence_coverage_percent == 100.0
    assert res_contra.evidence_coverage.factual_correctness_percent == 0.0


def test_gap2_claim_localization_offsets_quotes_decimals_semicolons_and_mixed_clauses() -> None:
    analyzer = ResponseAnalyzer()
    text = (
        'The textbook states "O(1) access is constant time." '
        "Pi is 3.14 approximately; A stack operates on a First-In-First-Out (FIFO) order."
    )
    spans = analyzer.extract_claim_spans(text)
    assert len(spans) == 3
    for sp in spans:
        assert text[sp.start : sp.end] == sp.text

    # Mixed-clause sentence: supported clause + contradicted clause -> flagged span narrows to contradicted clause
    service = PS2AnalysisService()
    mixed_sentence = (
        "A stack operates on a Last-In-First-Out (LIFO) order, "
        "but a queue removes the most recently inserted element first."
    )
    res = service.analyze_response(VerifyRequestV1(response_text=mixed_sentence))
    assert len(res.flagged_spans) >= 1
    flagged = res.flagged_spans[0]
    assert mixed_sentence[flagged.start : flagged.end] == flagged.text
    assert "queue" in flagged.text.lower()
    assert "stack" not in flagged.text.lower()


def test_gap3_reliability_score_aggregation_and_calibration_bounds() -> None:
    service = PS2AnalysisService()

    # Empty response rejected cleanly
    with pytest.raises(ValueError):
        service.analyze_response(VerifyRequestV1(response_text="   "))

    # Supported response -> high score + documented provisional weights
    res_ok = service.analyze_response(
        VerifyRequestV1(response_text="Binary search requires a sorted array and runs in O(log n) time.")
    )
    assert 80.0 <= res_ok.reliability_score <= 100.0
    assert res_ok.reliability_breakdown is not None
    assert res_ok.reliability_breakdown.weights == RELIABILITY_PROVISIONAL_WEIGHTS
    assert "provisional" in res_ok.reliability_breakdown.methodology_note.lower()
    assert res_ok.hallucination_probability_limitation is not None

    # Insufficient evidence -> low confidence (never invented), score in [0, 100]
    res_insuff = service.analyze_response(
        VerifyRequestV1(response_text="Quantum entanglement accelerates magnetic tape backup speeds.")
    )
    assert 0.0 <= res_insuff.reliability_score <= 100.0
    assert res_insuff.confidence <= 0.35

    cal = compute_calibration_metrics([(0.95, 1), (0.20, 0)])
    assert cal["count"] == 2
    assert cal["brier_score"] is not None and 0.0 <= cal["brier_score"] <= 1.0
    assert cal["ece"] is not None and 0.0 <= cal["ece"] <= 1.0


def test_gap4_internal_contradiction_detection_and_scope_distinction() -> None:
    analyzer = ResponseAnalyzer()
    detector = InternalContradictionDetector()

    # 1. Clear internal contradiction: same subject + same scope, incompatible bounds
    conflict_text = (
        "QuickSort has an average-case time complexity of O(n log n). "
        "QuickSort has an average-case time complexity of O(n^2)."
    )
    conflicts = detector.detect(analyzer.extract_claim_spans(conflict_text))
    assert len(conflicts) == 1
    assert conflicts[0].conflict_type == "incompatible_complexity_bound"

    # 2. Non-contradictory scope comparison: average-case vs worst-case
    scoped_text = (
        "QuickSort has an average-case time complexity of O(n log n). "
        "QuickSort has a worst-case time complexity of O(n^2)."
    )
    assert detector.detect(analyzer.extract_claim_spans(scoped_text)) == []

    # 3. Different topics -> NOT an internal contradiction
    distinct_topics = (
        "A stack operates on a Last-In-First-Out (LIFO) order. "
        "A queue operates on a First-In-First-Out (FIFO) order."
    )
    assert detector.detect(analyzer.extract_claim_spans(distinct_topics)) == []


def _ev(
    eid: str,
    text: str,
    source: str,
    authority: str = "high",
    synthetic: bool = False,
) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=eid,
        topic_id="TOPIC_007",
        claim=text,
        evidence_text=text,
        source_name=source,
        source_url="https://example.edu/ref",
        source_type="textbook",
        source_authority=authority,
        relevance_score=0.90,
        synthetic=synthetic,
    )


def test_gap5_evidence_sufficiency_measurement_and_synthetic_cap() -> None:
    evaluator = EvidenceSufficiencyEvaluator()

    # Strong authoritative evidence
    strong = VerificationResponse(
        claim="A stack operates in LIFO order.",
        predicted_label="SUPPORTED",
        evidence=[_ev("EVD_1", "A stack operates in LIFO order.", "NIST DADS", "high", False)],
        signals=VerificationSignals(
            evidence_relevance_score=0.92,
            support_score=0.95,
            contradiction_score=0.0,
            evidence_count=1,
        ),
        explanation="Supported",
    )
    s_strong = evaluator.evaluate(strong)
    assert s_strong.sufficiency_level == "SUFFICIENT"
    assert s_strong.abstain_recommended is False

    # Synthetic record authority must be capped (<= 0.50)
    synth = VerificationResponse(
        claim="A stack operates in LIFO order.",
        predicted_label="SUPPORTED",
        evidence=[_ev("EVD_SYNTH", "A stack operates in LIFO order.", "Synthetic Note", "high", True)],
        signals=VerificationSignals(
            evidence_relevance_score=0.90,
            support_score=0.90,
            contradiction_score=0.0,
            evidence_count=1,
        ),
        explanation="Supported",
    )
    s_synth = evaluator.evaluate(synth)
    assert s_synth.authority_score <= 0.50

    # Conflicting sources -> PARTIAL
    conflicting = VerificationResponse(
        claim="Test claim",
        predicted_label="PARTIALLY_SUPPORTED",
        evidence=[
            _ev("E1", "A", "S1", "high", False),
            _ev("E2", "B", "S2", "medium", False),
        ],
        signals=VerificationSignals(
            evidence_relevance_score=0.70,
            support_score=0.60,
            contradiction_score=0.55,
            evidence_count=2,
        ),
        explanation="Conflicting",
    )
    s_conf = evaluator.evaluate(conflicting)
    assert s_conf.has_conflicting_sources is True
    assert s_conf.sufficiency_level == "PARTIAL"

    # Missing evidence -> INSUFFICIENT + abstain
    missing = VerificationResponse(
        claim="Unknown claim",
        predicted_label="INSUFFICIENT_EVIDENCE",
        evidence=[],
        signals=VerificationSignals(
            evidence_relevance_score=0.0,
            support_score=0.0,
            contradiction_score=0.0,
            evidence_count=0,
        ),
        explanation="Missing",
    )
    s_miss = evaluator.evaluate(missing)
    assert s_miss.sufficiency_level == "INSUFFICIENT"
    assert s_miss.abstain_recommended is True


def test_gap6_and_gap7_decision_boundaries_and_human_review_priority() -> None:
    service = PS2AnalysisService()

    # 1. Insufficient evidence -> unverifiable + MEDIUM/REVIEW (never fabricated or CRITICAL)
    res_unv = service.analyze_response(
        VerifyRequestV1(response_text="Quantum entanglement accelerates magnetic tape backup speeds.")
    )
    assert res_unv.verdict == "unverifiable"
    assert res_unv.human_review_priority is not None
    assert res_unv.human_review_priority.priority_level == "MEDIUM"
    assert res_unv.human_review_priority.recommended_action == "REVIEW"

    # 2. Isolated 1-of-3 contradiction -> misleading (not entirely fabricated) + HIGH/BLOCK
    res_iso = service.analyze_response(
        VerifyRequestV1(
            response_text=(
                "A stack operates on a Last-In-First-Out (LIFO) order. "
                "Binary search requires a sorted array and runs in O(log n) time. "
                "A queue removes the most recently inserted element first."
            )
        )
    )
    assert res_iso.verdict == "misleading"
    assert res_iso.human_review_priority is not None
    assert res_iso.human_review_priority.priority_level in {"HIGH", "CRITICAL"}
    assert res_iso.human_review_priority.recommended_action == "BLOCK"

    # 3. Multiple/predominant contradictions -> fabricated + CRITICAL/BLOCK
    res_fab = service.analyze_response(
        VerifyRequestV1(
            response_text=(
                "A stack operates on a First-In-First-Out (FIFO) order. "
                "A queue removes the most recently inserted element first."
            )
        )
    )
    assert res_fab.verdict == "fabricated"
    assert res_fab.human_review_priority is not None
    assert res_fab.human_review_priority.priority_level == "CRITICAL"
    assert res_fab.human_review_priority.recommended_action == "BLOCK"

    # 4. Held-out P2 diagnostic evaluation passes 100%
    p2_eval = evaluate_p2_capabilities(service)
    assert p2_eval["verdict_accuracy"] == 1.0
    assert p2_eval["internal_contradiction_accuracy"] == 1.0
    assert p2_eval["evidence_sufficiency_accuracy"] == 1.0
    assert p2_eval["human_review_action_accuracy"] == 1.0

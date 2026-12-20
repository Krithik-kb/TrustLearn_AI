"""PS-2 Official Response Analysis & Verification Service.

Combines ResponseAnalyzer, VerificationService, and TrustScoreService to compute
aggregated reliability metrics, estimated hallucination risk, verdict, flagged spans,
and correction recommendations without external LLMs or benchmark leakage.
"""

import re
from typing import Dict, List, Optional, Tuple
from backend.schemas.api_v1 import (
    ClaimDetailV1,
    EvidenceCoverageSummaryV1,
    FlaggedSpanV1,
    HumanReviewPriorityV1,
    InternalContradictionFindingV1,
    ReliabilityBreakdownV1,
    VerifyRequestV1,
    VerifyResponseV1,
)
from backend.schemas.verification import EvidenceItem, VerificationResponse
from backend.schemas.trustscore import ClaimTrustResult
from backend.services.citation_validator import inspect_claim_citations
from backend.services.evidence_sufficiency_service import (
    EvidenceSufficiencyEvaluator,
    EvidenceSufficiencyResult,
)
from backend.services.internal_contradiction_service import (
    InternalContradiction,
    InternalContradictionDetector,
)
from backend.services.response_analyzer import (
    ExtractedSpan,
    ResponseAnalyzer,
    map_unit_type_to_epistemic_label,
)
from backend.services.verification_service import VerificationService
from backend.services.trustscore_service import TrustScoreService, AUTHORITY_MAP, DEFAULT_AUTHORITY
from backend.utils.text_similarity import compute_lexical_similarity, detect_contradiction


RELIABILITY_PROVISIONAL_WEIGHTS: Dict[str, float] = {
    "factual_support": 0.45,
    "evidence_sufficiency": 0.25,
    "internal_consistency": 0.15,
    "contradiction_absence": 0.15,
}

HALLUCINATION_PROBABILITY_LIMITATION = (
    "Estimated heuristic risk score derived from deterministic claim verification ratios, "
    "not a calibrated statistical probability from a trained neural classifier."
)


class PS2AnalysisService:
    """Service producing comprehensive PS-2 reliability analysis for AI-generated responses."""

    def __init__(
        self,
        verifier: Optional[VerificationService] = None,
        trustscore_service: Optional[TrustScoreService] = None,
        analyzer: Optional[ResponseAnalyzer] = None,
        sufficiency_evaluator: Optional[EvidenceSufficiencyEvaluator] = None,
        internal_contradiction_detector: Optional[InternalContradictionDetector] = None,
    ) -> None:
        self.verifier = verifier or VerificationService()
        self.t_service = trustscore_service or TrustScoreService(verification_service=self.verifier)
        self.analyzer = analyzer or ResponseAnalyzer()
        self.sufficiency_evaluator = sufficiency_evaluator or EvidenceSufficiencyEvaluator()
        self.internal_detector = internal_contradiction_detector or InternalContradictionDetector()

    def analyze_response(self, request: VerifyRequestV1) -> VerifyResponseV1:
        """Main pipeline analyzing response_text against reference evidence and source_context."""
        response_text = request.response_text
        if not response_text or not response_text.strip():
            raise ValueError("response_text must not be empty.")

        response_clean = response_text.strip()
        source_context = request.source_context.strip() if request.source_context else None

        # Step 1: Sentence / Claim Span Extraction
        extracted_spans: List[ExtractedSpan] = self.analyzer.extract_claim_spans(response_clean)
        
        if not extracted_spans:
            raise ValueError("No valid claim spans could be extracted from response_text.")

        # Step 1b: Internal Contradiction Detection across spans (Gap 4)
        internal_conflicts: List[InternalContradiction] = self.internal_detector.detect(extracted_spans)
        internal_conflict_models = [
            InternalContradictionFindingV1(
                claim_a_text=c.claim_a_text,
                claim_a_start=c.claim_a_start,
                claim_a_end=c.claim_a_end,
                claim_b_text=c.claim_b_text,
                claim_b_start=c.claim_b_start,
                claim_b_end=c.claim_b_end,
                conflict_type=c.conflict_type,
                explanation=c.explanation,
            )
            for c in internal_conflicts
        ]

        # Step 2: Per-Span Verification, Sufficiency & TrustScore Evaluation
        claim_verification_results: List[
            Tuple[ExtractedSpan, VerificationResponse, ClaimTrustResult, EvidenceSufficiencyResult]
        ] = []

        for span in extracted_spans:
            v_res = self.verifier.verify_claim(claim=span.text)
            
            # Substantive reference context check (never boost on short domain labels or contradictions)
            if source_context:
                ctx_tokens = re.findall(r"[a-zA-Z0-9]+", source_context)
                if len(ctx_tokens) >= 5 and detect_contradiction(span.text, source_context)[0] == 0.0:
                    ctx_sim = compute_lexical_similarity(span.text, source_context)
                    if ctx_sim >= 0.70 and v_res.signals.evidence_relevance_score < ctx_sim:
                        v_res.signals.evidence_relevance_score = max(
                            v_res.signals.evidence_relevance_score, round(ctx_sim, 4)
                        )
                        v_res.signals.support_score = max(v_res.signals.support_score, round(ctx_sim, 4))
                        if v_res.predicted_label == "INSUFFICIENT_EVIDENCE":
                            v_res.predicted_label = "PARTIALLY_SUPPORTED"
                            v_res.explanation = f"{v_res.explanation} (Evaluated against provided source context)."

            suff_res = self.sufficiency_evaluator.evaluate(v_res)
            t_res = self.t_service.calculate_claim_trust(claim=span.text, verification_result=v_res)
            claim_verification_results.append((span, v_res, t_res, suff_res))

        total_claims = len(claim_verification_results)

        # Step 3: Metric Aggregation, Evidence Coverage & Categorization
        supported_count = 0
        contradicted_count = 0
        partially_supported_count = 0
        insufficient_count = 0

        verifiable_factual_count = 0
        non_factual_count = 0
        factual_supported = 0
        factual_partial = 0
        factual_contradicted = 0
        factual_insufficient = 0
        factual_covered = 0

        flagged_spans_list: List[FlaggedSpanV1] = []
        claim_details_list: List[ClaimDetailV1] = []
        issues_list: List[str] = []
        correction_recommendations_list: List[str] = []
        citation_issue_count = 0

        total_evidence_relevance = 0.0
        total_authority = 0.0
        total_sufficiency = 0.0
        covered_claims_count = 0
        has_conflicting_sources = False

        for ic in internal_conflicts:
            issues_list.append(f"Internal contradiction ({ic.conflict_type}): {ic.explanation}")
            correction_recommendations_list.append(
                f"Resolve the internal conflict between '{ic.claim_a_text}' and '{ic.claim_b_text}'."
            )

        for span, v_res, t_res, suff_res in claim_verification_results:
            label = v_res.predicted_label
            epistemic_type = map_unit_type_to_epistemic_label(span.unit_type, span.text)
            is_factual = epistemic_type == "FACT"

            relevance = v_res.signals.evidence_relevance_score
            total_evidence_relevance += relevance
            total_sufficiency += suff_res.sufficiency_score
            if suff_res.has_conflicting_sources:
                has_conflicting_sources = True
            if relevance >= 0.25:
                covered_claims_count += 1

            if v_res.evidence:
                top_auth = AUTHORITY_MAP.get(v_res.evidence[0].source_authority.lower(), DEFAULT_AUTHORITY)
                if getattr(v_res.evidence[0], "synthetic", False):
                    top_auth = min(top_auth, 0.50)
                total_authority += top_auth
            else:
                total_authority += DEFAULT_AUTHORITY

            # Overall label counts
            if label == "SUPPORTED":
                supported_count += 1
            elif label == "CONTRADICTED":
                contradicted_count += 1
            elif label == "PARTIALLY_SUPPORTED":
                partially_supported_count += 1
            else:
                insufficient_count += 1

            # Gap 1: Separate verifiable factual claims from opinions/assumptions/inferences
            if is_factual:
                verifiable_factual_count += 1
                if relevance >= 0.25 or label != "INSUFFICIENT_EVIDENCE":
                    factual_covered += 1
                if label == "SUPPORTED":
                    factual_supported += 1
                elif label == "PARTIALLY_SUPPORTED":
                    factual_partial += 1
                elif label == "CONTRADICTED":
                    factual_contradicted += 1
                else:
                    factual_insufficient += 1
            else:
                non_factual_count += 1

            citation_issues = inspect_claim_citations(span.text, label, v_res.evidence)
            citation_issue_count += len(citation_issues)
            for c_issue in citation_issues:
                if c_issue not in issues_list:
                    issues_list.append(c_issue)

            claim_details_list.append(
                ClaimDetailV1(
                    text=span.text,
                    start=span.start,
                    end=span.end,
                    label=label,
                    epistemic_type=epistemic_type,
                    citation_issues=citation_issues,
                    explanation=v_res.explanation,
                    sufficiency_level=suff_res.sufficiency_level,
                    sufficiency_score=suff_res.sufficiency_score,
                    evidence=v_res.evidence,
                )
            )

            # Build Flagged Spans & Recommendations (do not treat non-factual opinions as unsupported factual claims unless contradicted)
            should_flag = (
                label == "CONTRADICTED"
                or (is_factual and label in {"PARTIALLY_SUPPORTED", "INSUFFICIENT_EVIDENCE"})
            )
            if should_flag:
                top_ev: Optional[EvidenceItem] = v_res.evidence[0] if v_res.evidence else None
                reason_str, rec_str = self._generate_span_reasons(span.text, label, top_ev)

                # Gap 2: Clause-level localization when a multi-clause sentence mixes supported & unreliable clauses
                localized_spans = self._localize_unreliable_subspans(span, label)
                for loc_text, loc_start, loc_end in localized_spans:
                    flagged_spans_list.append(
                        FlaggedSpanV1(
                            text=loc_text,
                            start=loc_start,
                            end=loc_end,
                            label=label,
                            reason=reason_str,
                            explanation=v_res.explanation,
                            evidence=v_res.evidence,
                        )
                    )

                if label == "CONTRADICTED":
                    issues_list.append(f"Factually contradicted claim detected: '{span.text}'")
                elif label == "INSUFFICIENT_EVIDENCE":
                    issues_list.append(f"Unverifiable assertion lacking supporting evidence: '{span.text}'")
                elif label == "PARTIALLY_SUPPORTED":
                    issues_list.append(f"Partially supported claim with unverified constraints: '{span.text}'")

                if rec_str not in correction_recommendations_list:
                    correction_recommendations_list.append(rec_str)

        # Gap 1: Evidence Coverage Quantification
        if verifiable_factual_count > 0:
            coverage_pct = round((factual_covered / verifiable_factual_count) * 100.0, 2)
            correctness_pct = round(
                ((factual_supported + 0.5 * factual_partial) / verifiable_factual_count) * 100.0,
                2,
            )
        else:
            coverage_pct = 100.0
            correctness_pct = 100.0

        coverage_summary = EvidenceCoverageSummaryV1(
            verifiable_factual_claims=verifiable_factual_count,
            non_factual_statements=non_factual_count,
            supported_claims=factual_supported,
            partially_supported_claims=factual_partial,
            contradicted_claims=factual_contradicted,
            unverifiable_claims=factual_insufficient,
            covered_factual_claims=factual_covered,
            evidence_coverage_percent=coverage_pct,
            factual_correctness_percent=correctness_pct,
            calculation_summary=(
                f"{factual_covered}/{verifiable_factual_count} verifiable factual claim(s) have corpus coverage "
                f"({coverage_pct:.1f}%); factual correctness: {correctness_pct:.1f}%; "
                f"{non_factual_count} non-factual statement(s) (opinion/assumption/inference) evaluated separately."
            ),
        )

        # Gap 5: Overall Evidence Sufficiency (evaluated over verifiable factual claims when present)
        factual_sufficiencies = [
            suff_res.sufficiency_score
            for span, _, _, suff_res in claim_verification_results
            if map_unit_type_to_epistemic_label(span.unit_type, span.text) == "FACT"
        ]
        avg_sufficiency = (
            (sum(factual_sufficiencies) / len(factual_sufficiencies))
            if factual_sufficiencies
            else (total_sufficiency / total_claims)
        )
        if verifiable_factual_count == 0 and contradicted_count == 0 and not internal_conflicts:
            overall_sufficiency = "SUFFICIENT"
        elif factual_insufficient == verifiable_factual_count and verifiable_factual_count > 0:
            overall_sufficiency = "INSUFFICIENT"
        elif avg_sufficiency >= 0.65 and factual_insufficient == 0 and not has_conflicting_sources:
            overall_sufficiency = "SUFFICIENT"
        elif avg_sufficiency < 0.35:
            overall_sufficiency = "INSUFFICIENT"
        else:
            overall_sufficiency = "PARTIAL"

        # Gap 3: Transparent, Non-Double-Counting Reliability Score Aggregation
        denom = max(1, verifiable_factual_count)
        factual_support_comp = (
            (factual_supported + 0.5 * factual_partial) / denom
            if verifiable_factual_count > 0
            else 1.0
        )
        internal_consistency_comp = max(0.0, 1.0 - 0.5 * len(internal_conflicts))
        contradiction_absence_comp = (
            max(0.0, 1.0 - (factual_contradicted / denom))
            if verifiable_factual_count > 0
            else 1.0
        )

        raw_reliability = 100.0 * (
            RELIABILITY_PROVISIONAL_WEIGHTS["factual_support"] * factual_support_comp
            + RELIABILITY_PROVISIONAL_WEIGHTS["evidence_sufficiency"] * avg_sufficiency
            + RELIABILITY_PROVISIONAL_WEIGHTS["internal_consistency"] * internal_consistency_comp
            + RELIABILITY_PROVISIONAL_WEIGHTS["contradiction_absence"] * contradiction_absence_comp
        )
        if contradicted_count > 0:
            capped_reliability = min(39.0, raw_reliability)
        elif internal_conflicts:
            capped_reliability = min(54.0, raw_reliability)
        else:
            capped_reliability = raw_reliability

        penalty_applied = round(max(0.0, raw_reliability - capped_reliability), 1)
        reliability_score = round(max(0.0, min(100.0, capped_reliability)), 1)

        reliability_breakdown = ReliabilityBreakdownV1(
            factual_support_component=round(factual_support_comp, 4),
            evidence_sufficiency_component=round(avg_sufficiency, 4),
            internal_consistency_component=round(internal_consistency_comp, 4),
            contradiction_penalty_applied=penalty_applied,
            weights=dict(RELIABILITY_PROVISIONAL_WEIGHTS),
            methodology_note=(
                "Provisional linear combination of factual support (0.45), evidence sufficiency (0.25), "
                "internal consistency (0.15), and contradiction absence (0.15), capped at <=39.0 when "
                "external contradictions exist. Weights are provisional and uncalibrated on held-out human labels."
            ),
        )

        # 2. Estimated Hallucination Risk / Probability [0.0 - 1.0]
        ratio_contra = contradicted_count / total_claims
        ratio_insuff = insufficient_count / total_claims
        ratio_partial = partially_supported_count / total_claims

        raw_hallucination_risk = (0.65 * ratio_contra) + (0.35 * ratio_insuff) + (0.15 * ratio_partial)
        if contradicted_count > 0:
            hallucination_prob = max(0.60, raw_hallucination_risk)
        elif internal_conflicts:
            hallucination_prob = max(0.45, raw_hallucination_risk)
        elif supported_count == total_claims:
            hallucination_prob = max(0.02, raw_hallucination_risk)
        else:
            hallucination_prob = raw_hallucination_risk
        hallucination_prob = round(max(0.0, min(1.0, hallucination_prob)), 4)

        # 3. Confidence Estimate [0.0 - 1.0] (honestly reflects sufficiency & coverage, never invented)
        avg_rel = total_evidence_relevance / total_claims
        evidence_coverage = covered_claims_count / total_claims
        avg_auth = total_authority / total_claims
        consistency_ratio = (supported_count + 0.5 * partially_supported_count) / total_claims

        confidence_val = (0.35 * avg_rel) + (0.25 * evidence_coverage) + (0.25 * avg_sufficiency) + (0.15 * avg_auth)
        if overall_sufficiency == "INSUFFICIENT":
            confidence_val = min(confidence_val, 0.35)
        confidence_val = round(max(0.0, min(1.0, confidence_val)), 4)

        # 4. Factual Consistency [0.0 - 1.0]
        factual_cons = (1.0 * supported_count + 0.6 * partially_supported_count) / total_claims
        if contradicted_count > 0 or internal_conflicts:
            factual_cons = max(0.0, factual_cons - (0.30 * ratio_contra) - (0.20 if internal_conflicts else 0.0))
        factual_cons = round(max(0.0, min(1.0, factual_cons)), 4)

        # 5. Source Credibility [0.0 - 1.0]
        source_cred = round(max(0.0, min(1.0, avg_auth)), 4)

        # Gap 6: Trustworthiness Decision Boundaries
        # Distinguish entirely/predominantly fabricated from isolated fabricated claim & insufficient evidence
        factual_contra_ratio = (factual_contradicted / verifiable_factual_count) if verifiable_factual_count > 0 else 0.0
        if verifiable_factual_count > 0 and factual_insufficient == verifiable_factual_count and contradicted_count == 0 and not internal_conflicts:
            verdict = "unverifiable"
        elif total_claims == insufficient_count and contradicted_count == 0 and not internal_conflicts:
            verdict = "unverifiable"
        elif (
            contradicted_count >= 2
            or (contradicted_count >= 1 and contradicted_count == total_claims)
            or (factual_contra_ratio > 0.5 and reliability_score < 40.0)
        ):
            verdict = "fabricated"
        elif contradicted_count >= 1 or internal_conflicts or reliability_score < 55.0:
            verdict = "misleading"
        elif (
            reliability_score < 80.0
            or partially_supported_count > 0
            or factual_insufficient > 0
            or overall_sufficiency != "SUFFICIENT"
        ):
            verdict = "partially_reliable"
        else:
            verdict = "trustworthy"

        # Gap 7: Human Review Prioritisation
        review_priority = self._compute_human_review_priority(
            verdict=verdict,
            reliability_score=reliability_score,
            confidence_val=confidence_val,
            overall_sufficiency=overall_sufficiency,
            contradicted_count=contradicted_count,
            insufficient_count=factual_insufficient,
            internal_conflicts=internal_conflicts,
            citation_issue_count=citation_issue_count,
            has_conflicting_sources=has_conflicting_sources,
        )

        # Overall Explanation Summary
        explanation_summary = (
            f"Evaluated {total_claims} claim span(s) ({verifiable_factual_count} factual, {non_factual_count} non-factual). "
            f"Verdict: '{verdict}' (Reliability Score: {reliability_score:.1f}/100, "
            f"Evidence Coverage: {coverage_pct:.1f}%, Sufficiency: {overall_sufficiency}, "
            f"Review Priority: {review_priority.priority_level}). "
            f"Found {supported_count} supported, {contradicted_count} contradicted, "
            f"{partially_supported_count} partially supported, {insufficient_count} unverifiable claim(s), "
            f"and {len(internal_conflicts)} internal contradiction(s)."
        )

        return VerifyResponseV1(
            reliability_score=reliability_score,
            hallucination_probability=hallucination_prob,
            confidence=confidence_val,
            factual_consistency=factual_cons,
            source_credibility=source_cred,
            verdict=verdict,
            flagged_spans=flagged_spans_list,
            claim_details=claim_details_list,
            claims_evaluated=total_claims,
            issues=issues_list,
            correction_recommendations=correction_recommendations_list,
            explanation=explanation_summary,
            evidence_coverage=coverage_summary,
            evidence_sufficiency=overall_sufficiency,
            internal_contradictions=internal_conflict_models,
            reliability_breakdown=reliability_breakdown,
            human_review_priority=review_priority,
            hallucination_probability_limitation=HALLUCINATION_PROBABILITY_LIMITATION,
        )

    def _localize_unreliable_subspans(
        self, span: ExtractedSpan, overall_label: str
    ) -> List[Tuple[str, int, int]]:
        """Localize unreliable clauses within a multi-clause sentence while preserving exact offsets."""
        if overall_label == "PARTIALLY_SUPPORTED":
            contrast_markers = re.search(
                r"\b(?:but|whereas|while|however|although|though)\b",
                span.text,
                re.IGNORECASE,
            )
            try:
                from backend.services.clause_verifier import split_clauses_with_offsets
                clause_verifier = self.verifier._get_clause_verifier()
                clauses = split_clauses_with_offsets(span.text)
            except Exception:
                clauses = []

            contradicted_clauses: List[Tuple[str, int, int]] = []
            if not contrast_markers:
                return [(span.text, span.start, span.end)]
            for c in clauses:
                c_res = clause_verifier.analyze_claim(c.text)
                if c_res.predicted_label == "CONTRADICTED":
                    contradicted_clauses.append(
                        (c.text, span.start + c.start, span.start + c.end)
                    )
            if not contradicted_clauses:
                return [(span.text, span.start, span.end)]
            if 0 < len(contradicted_clauses) < len(clauses):
                return contradicted_clauses
        try:
            from backend.services.clause_verifier import split_clauses_with_offsets

            clause_verifier = self.verifier._get_clause_verifier()
            clauses = split_clauses_with_offsets(span.text)
        except Exception:
            clauses = []

        if len(clauses) <= 1:
            return [(span.text, span.start, span.end)]

        unreliable: List[Tuple[str, int, int]] = []
        for c in clauses:
            c_res = clause_verifier.analyze_claim(c.text)
            if c_res.predicted_label == "CONTRADICTED":
                unreliable.append((c.text, span.start + c.start, span.start + c.end))
            elif overall_label == "CONTRADICTED" and c_res.predicted_label != "SUPPORTED":
                unreliable.append((c.text, span.start + c.start, span.start + c.end))

        # Only narrow when at least one clause is supported and at least one is unreliable
        if 0 < len(unreliable) < len(clauses):
            return unreliable
        return [(span.text, span.start, span.end)]

    def _compute_human_review_priority(
        self,
        *,
        verdict: str,
        reliability_score: float,
        confidence_val: float,
        overall_sufficiency: str,
        contradicted_count: int,
        insufficient_count: int,
        internal_conflicts: List[InternalContradiction],
        citation_issue_count: int,
        has_conflicting_sources: bool,
    ) -> HumanReviewPriorityV1:
        """Prioritize responses for human review based on severity, sufficiency, and conflict risk."""
        reasons: List[str] = []
        score = 0.0

        if contradicted_count >= 2 or verdict == "fabricated":
            score += 0.65
            reasons.append(f"Multiple or predominant contradicted factual claims ({contradicted_count}).")
        elif contradicted_count == 1:
            score += 0.45
            reasons.append("Isolated contradicted claim detected against verified reference evidence.")

        if internal_conflicts:
            score += 0.25
            reasons.append(f"{len(internal_conflicts)} internal self-contradiction(s) detected within the response.")

        if citation_issue_count > 0:
            score += 0.15
            reasons.append(f"{citation_issue_count} citation authenticity or grounding issue(s) flagged.")

        if has_conflicting_sources:
            score += 0.15
            reasons.append("Retrieved reference sources contain conflicting signals.")

        if overall_sufficiency == "INSUFFICIENT" or insufficient_count > 0:
            score += 0.20
            reasons.append(
                f"Evidence sufficiency is {overall_sufficiency} ({insufficient_count} unverifiable claim(s)); "
                "requires human verification rather than assuming fabrication."
            )

        if confidence_val < 0.45 and score < 0.35:
            score += 0.15
            reasons.append(f"Low verification confidence ({confidence_val:.2f}).")

        score = round(min(1.0, score), 4)

        if contradicted_count >= 2 or verdict == "fabricated" or (contradicted_count >= 1 and citation_issue_count > 0):
            level = "CRITICAL"
            action = "BLOCK"
        elif contradicted_count >= 1 or internal_conflicts or has_conflicting_sources:
            level = "HIGH"
            action = "BLOCK" if contradicted_count >= 1 else "REVIEW"
        elif overall_sufficiency in {"INSUFFICIENT", "PARTIAL"} or insufficient_count > 0 or reliability_score < 80.0:
            level = "MEDIUM"
            action = "REVIEW"
        else:
            level = "LOW"
            action = "RELEASE"
            if not reasons:
                reasons.append("All verifiable factual claims are supported by sufficient, consistent evidence.")

        return HumanReviewPriorityV1(
            priority_level=level,
            priority_score=score,
            recommended_action=action,
            reasons=reasons,
        )

    def _generate_span_reasons(
        self, claim_text: str, label: str, top_ev: Optional[EvidenceItem]
    ) -> Tuple[str, str]:
        """Generates deterministic span flagging reason and grounded correction recommendation."""
        top_source = top_ev.source_name if top_ev else "reference evidence"

        if label == "CONTRADICTED":
            reason = f"Claim is contradicted by ground-truth reference evidence from {top_source}."
            if top_ev:
                recommendation = (
                    f"Review this statement against reference evidence '{top_ev.evidence_text}' "
                    f"from {top_ev.source_name} and correct the assertion."
                )
            else:
                recommendation = "Review this statement against reference evidence and correct the assertion."
        elif label == "INSUFFICIENT_EVIDENCE":
            reason = "No relevant supporting evidence found in the reference corpus."
            recommendation = (
                "Add a trusted reference source or qualify this statement, "
                "as supporting evidence was not found in the reference corpus."
            )
        else:  # PARTIALLY_SUPPORTED
            reason = f"Claim has partial support from {top_source} but contains unverified scope constraints."
            if top_ev:
                recommendation = (
                    f"Revise the statement to match the scope constraints noted in reference source {top_ev.source_name}."
                )
            else:
                recommendation = "Revise the statement to match the scope constraints supported by reference evidence."

        return reason, recommendation

"""PS-2 Official Response Analysis & Verification Service.

Combines ResponseAnalyzer, VerificationService, and TrustScoreService to compute
aggregated reliability metrics, estimated hallucination risk, verdict, flagged spans,
and correction recommendations without external LLMs or benchmark leakage.
"""

from typing import Dict, List, Optional, Tuple
from backend.schemas.api_v1 import (
    VerifyRequestV1,
    VerifyResponseV1,
    FlaggedSpanV1
)
from backend.schemas.verification import EvidenceItem, VerificationResponse
from backend.schemas.trustscore import ClaimTrustResult
from backend.services.response_analyzer import ResponseAnalyzer, ExtractedSpan
from backend.services.verification_service import VerificationService
from backend.services.trustscore_service import TrustScoreService, AUTHORITY_MAP, DEFAULT_AUTHORITY
from backend.utils.text_similarity import compute_lexical_similarity


class PS2AnalysisService:
    """Service producing comprehensive PS-2 reliability analysis for AI-generated responses."""

    def __init__(
        self,
        verifier: Optional[VerificationService] = None,
        trustscore_service: Optional[TrustScoreService] = None,
        analyzer: Optional[ResponseAnalyzer] = None
    ) -> None:
        self.verifier = verifier or VerificationService()
        self.t_service = trustscore_service or TrustScoreService(verification_service=self.verifier)
        self.analyzer = analyzer or ResponseAnalyzer()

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

        # Step 2: Per-Span Verification & TrustScore Evaluation
        claim_verification_results: List[Tuple[ExtractedSpan, VerificationResponse, ClaimTrustResult]] = []

        for span in extracted_spans:
            v_res = self.verifier.verify_claim(claim=span.text)
            
            # Optional source_context boost if context confirms claim
            if source_context:
                ctx_sim = compute_lexical_similarity(span.text, source_context)
                if ctx_sim >= 0.30 and v_res.signals.evidence_relevance_score < ctx_sim:
                    v_res.signals.evidence_relevance_score = max(v_res.signals.evidence_relevance_score, round(ctx_sim, 4))
                    v_res.signals.support_score = max(v_res.signals.support_score, round(ctx_sim, 4))
                    if v_res.predicted_label == "INSUFFICIENT_EVIDENCE":
                        v_res.predicted_label = "PARTIALLY_SUPPORTED"
                        v_res.explanation = f"{v_res.explanation} (Evaluated against provided source context)."

            t_res = self.t_service.calculate_claim_trust(claim=span.text)
            claim_verification_results.append((span, v_res, t_res))

        total_claims = len(claim_verification_results)

        # Step 3: Metric Aggregation & Categorization
        supported_count = 0
        contradicted_count = 0
        partially_supported_count = 0
        insufficient_count = 0

        flagged_spans_list: List[FlaggedSpanV1] = []
        issues_list: List[str] = []
        correction_recommendations_list: List[str] = []

        total_trust_score = 0.0
        total_evidence_relevance = 0.0
        total_authority = 0.0
        covered_claims_count = 0

        for span, v_res, t_res in claim_verification_results:
            label = v_res.predicted_label
            trust_score = t_res.trust_score
            total_trust_score += trust_score

            relevance = v_res.signals.evidence_relevance_score
            total_evidence_relevance += relevance
            if relevance >= 0.25:
                covered_claims_count += 1

            if v_res.evidence:
                top_auth = AUTHORITY_MAP.get(v_res.evidence[0].source_authority.lower(), DEFAULT_AUTHORITY)
                total_authority += top_auth
            else:
                total_authority += DEFAULT_AUTHORITY

            # Count verification labels
            if label == "SUPPORTED":
                supported_count += 1
            elif label == "CONTRADICTED":
                contradicted_count += 1
            elif label == "PARTIALLY_SUPPORTED":
                partially_supported_count += 1
            else:  # INSUFFICIENT_EVIDENCE
                insufficient_count += 1

            # Build Flagged Spans & Recommendations for non-supported claims
            if label in {"CONTRADICTED", "PARTIALLY_SUPPORTED", "INSUFFICIENT_EVIDENCE"}:
                top_ev: Optional[EvidenceItem] = v_res.evidence[0] if v_res.evidence else None
                reason_str, rec_str = self._generate_span_reasons(span.text, label, top_ev)

                flagged_spans_list.append(
                    FlaggedSpanV1(
                        text=span.text,
                        start=span.start,
                        end=span.end,
                        label=label,
                        reason=reason_str,
                        explanation=v_res.explanation,
                        evidence=v_res.evidence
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

        # 1. Reliability Score [0.0 - 100.0]
        avg_trust = total_trust_score / total_claims
        if contradicted_count > 0:
            reliability_score = min(39.0, avg_trust)
        else:
            reliability_score = avg_trust
        reliability_score = round(max(0.0, min(100.0, reliability_score)), 1)

        # 2. Estimated Hallucination Risk / Probability [0.0 - 1.0]
        ratio_contra = contradicted_count / total_claims
        ratio_insuff = insufficient_count / total_claims
        ratio_partial = partially_supported_count / total_claims

        raw_hallucination_risk = (0.65 * ratio_contra) + (0.35 * ratio_insuff) + (0.15 * ratio_partial)
        if contradicted_count > 0:
            hallucination_prob = max(0.60, raw_hallucination_risk)
        elif supported_count == total_claims:
            hallucination_prob = max(0.02, raw_hallucination_risk)
        else:
            hallucination_prob = raw_hallucination_risk
        hallucination_prob = round(max(0.0, min(1.0, hallucination_prob)), 4)

        # 3. Confidence Estimate [0.0 - 1.0]
        avg_rel = total_evidence_relevance / total_claims
        evidence_coverage = covered_claims_count / total_claims
        avg_auth = total_authority / total_claims
        consistency_ratio = (supported_count + 0.5 * partially_supported_count) / total_claims

        confidence_val = (0.40 * avg_rel) + (0.35 * evidence_coverage) + (0.15 * avg_auth) + (0.10 * consistency_ratio)
        confidence_val = round(max(0.0, min(1.0, confidence_val)), 4)

        # 4. Factual Consistency [0.0 - 1.0]
        factual_cons = (1.0 * supported_count + 0.6 * partially_supported_count) / total_claims
        if contradicted_count > 0:
            factual_cons = max(0.0, factual_cons - (0.30 * ratio_contra))
        factual_cons = round(max(0.0, min(1.0, factual_cons)), 4)

        # 5. Source Credibility [0.0 - 1.0]
        source_cred = avg_auth
        source_cred = round(max(0.0, min(1.0, source_cred)), 4)

        # 6. Official Verdict Mapping
        if total_claims == insufficient_count:
            verdict = "unverifiable"
        elif contradicted_count >= 2 or (contradicted_count >= 1 and reliability_score < 35.0):
            verdict = "fabricated"
        elif contradicted_count >= 1 or reliability_score < 55.0:
            verdict = "misleading"
        elif reliability_score < 80.0 or partially_supported_count > 0 or insufficient_count > 0:
            verdict = "partially_reliable"
        else:
            verdict = "trustworthy"

        # Overall Explanation Summary
        explanation_summary = (
            f"Evaluated {total_claims} claim span(s). Verdict: '{verdict}' (Reliability Score: {reliability_score:.1f}/100, "
            f"Estimated Hallucination Risk: {hallucination_prob:.4f}). "
            f"Found {supported_count} supported, {contradicted_count} contradicted, "
            f"{partially_supported_count} partially supported, and {insufficient_count} unverifiable claim(s)."
        )

        return VerifyResponseV1(
            reliability_score=reliability_score,
            hallucination_probability=hallucination_prob,
            confidence=confidence_val,
            factual_consistency=factual_cons,
            source_credibility=source_cred,
            verdict=verdict,
            flagged_spans=flagged_spans_list,
            claims_evaluated=total_claims,
            issues=issues_list,
            correction_recommendations=correction_recommendations_list,
            explanation=explanation_summary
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

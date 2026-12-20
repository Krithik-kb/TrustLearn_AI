"""TrustScore Engine Service (PS-2 Reliability Scoring).

Calculates deterministic, evidence-backed TrustScores for claims and learning content.

ANTI-DATA-LEAKAGE GUARANTEE:
This service strictly depends on VerificationService and reference evidence.
It DOES NOT load, read, or reference datasets/verification_benchmark.csv or expected_label.
"""

from typing import Dict, List, Optional, Tuple
from backend.schemas.trustscore import (
    ClaimTrustResult,
    ContentTrustResult,
    ContentTrustRequest
)
from backend.schemas.verification import VerificationResponse
from backend.services.verification_service import VerificationService
from backend.utils.dataset_loader import get_all_learning_content


# Transparent Factor Weights for TrustScore Engine
TRUST_WEIGHTS: Dict[str, float] = {
    "evidence_support": 0.30,
    "evidence_relevance": 0.20,
    "source_authority": 0.20,
    "verification_consistency": 0.15,
    "evidence_coverage": 0.15,
}

# Deterministic Source Authority Mapping (Normalized 0.0 - 1.0)
AUTHORITY_MAP: Dict[str, float] = {
    "high": 1.0,
    "medium": 0.7,
    "low": 0.4
}
DEFAULT_AUTHORITY: float = 0.5


class TrustScoreService:
    """Service executing claim-level and content-level TrustScore calculations."""

    def __init__(self, verification_service: Optional[VerificationService] = None) -> None:
        self.verifier = verification_service or VerificationService()
        self.weights = TRUST_WEIGHTS

    def calculate_claim_trust(
        self,
        claim: str,
        topic_id: Optional[str] = None,
        verification_result: Optional[VerificationResponse] = None
    ) -> ClaimTrustResult:
        """Calculates a deterministic claim-level TrustScore [0.0 - 100.0]."""
        v_res = verification_result or self.verifier.verify_claim(claim=claim, topic_id=topic_id)
        
        predicted_label = v_res.predicted_label
        signals = v_res.signals
        evidence_list = v_res.evidence

        # Factor 1: Evidence Support (0.0 - 1.0)
        if predicted_label == "SUPPORTED":
            supp_factor = max(0.75, signals.support_score)
        elif predicted_label == "PARTIALLY_SUPPORTED":
            supp_factor = 0.60
        elif predicted_label == "INSUFFICIENT_EVIDENCE":
            supp_factor = 0.30
        else:  # CONTRADICTED
            supp_factor = 0.0

        # Factor 2: Evidence Relevance (0.0 - 1.0)
        rel_factor = signals.evidence_relevance_score

        # Factor 3: Source Authority (0.0 - 1.0)
        if evidence_list:
            top_auth = AUTHORITY_MAP.get(evidence_list[0].source_authority.lower(), DEFAULT_AUTHORITY)
            all_auths = [AUTHORITY_MAP.get(ev.source_authority.lower(), DEFAULT_AUTHORITY) for ev in evidence_list]
            auth_factor = round(0.7 * top_auth + 0.3 * (sum(all_auths) / len(all_auths)), 4)
        else:
            auth_factor = DEFAULT_AUTHORITY


        # Factor 4: Verification Consistency (0.0 - 1.0)
        if predicted_label == "SUPPORTED" and signals.contradiction_score == 0.0:
            cons_factor = 1.0
        elif predicted_label == "PARTIALLY_SUPPORTED" and signals.contradiction_score < 0.2:
            cons_factor = 0.75
        elif predicted_label == "INSUFFICIENT_EVIDENCE":
            cons_factor = 0.40
        else:  # CONTRADICTED
            cons_factor = 0.0

        # Base Score (0.0 - 100.0)
        weighted_val = (
            supp_factor * 0.35 +
            rel_factor * 0.25 +
            auth_factor * 0.25 +
            cons_factor * 0.15
        )
        base_trust = round(weighted_val * 100.0, 1)

        # Contradiction Penalty
        penalty = 0.0
        if predicted_label == "CONTRADICTED" or signals.contradiction_score >= 0.40:
            penalty = 60.0
            final_claim_trust = max(0.0, min(35.0, base_trust - penalty))
        elif signals.contradiction_score > 0.20:
            penalty = 20.0
            final_claim_trust = max(0.0, base_trust - penalty)
        else:
            final_claim_trust = min(100.0, max(0.0, base_trust))

        final_claim_trust = round(final_claim_trust, 1)

        # Generate Claim Rationale
        top_source = evidence_list[0].source_name if evidence_list else "unknown source"
        if predicted_label == "SUPPORTED":
            explanation = f"Claim TrustScore: {final_claim_trust}/100. Supported by relevant evidence from {top_source}."
        elif predicted_label == "CONTRADICTED":
            explanation = f"Claim TrustScore: {final_claim_trust}/100. Contradicted by reference evidence from {top_source}."
        elif predicted_label == "PARTIALLY_SUPPORTED":
            explanation = f"Claim TrustScore: {final_claim_trust}/100. Evidence from {top_source} provides partial support with noted constraints."
        else:
            explanation = f"Claim TrustScore: {final_claim_trust}/100. Insufficient relevant evidence found in reference corpus."

        return ClaimTrustResult(
            claim=claim,
            predicted_label=predicted_label,
            trust_score=final_claim_trust,
            evidence_support=round(supp_factor, 4),
            evidence_relevance=round(rel_factor, 4),
            source_authority=round(auth_factor, 4),
            verification_consistency=round(cons_factor, 4),
            contradiction_penalty=penalty,
            explanation=explanation,
            evidence=list(evidence_list)
        )

    def calculate_content_trust(self, request: ContentTrustRequest) -> ContentTrustResult:
        """Calculates aggregated content-level TrustScore."""
        c_id = request.content_id
        claims = request.claims
        t_id = request.topic_id

        title: Optional[str] = None

        # Resolve content metadata if content_id supplied
        if c_id:
            all_content = get_all_learning_content()
            matched = next((c for c in all_content if c["content_id"] == c_id), None)
            if matched:
                title = matched.get("title")
                if not t_id:
                    t_id = matched.get("topic_id")

        # Edge Case: No explicit claims provided
        if not claims:
            return ContentTrustResult(
                content_id=c_id,
                title=title,
                trust_score=0.0,
                trust_status="CLAIM_DATA_UNAVAILABLE",
                evidence_coverage=0.0,
                claims_evaluated=0,
                claim_results=[],
                explanation="TrustScore unavailable: No explicit claim data was supplied or available for this content.",
                limitations=[
                    "learning_content.csv does not contain pre-extracted claim fields.",
                    "Content without explicit claims receives CLAIM_DATA_UNAVAILABLE status.",
                    "TrustScore is an explainable MVP heuristic for evidence-backed reliability."
                ]
            )

        # Evaluate claim-level trust for each claim
        claim_results: List[ClaimTrustResult] = []
        covered_claims_count = 0

        for claim_text in claims:
            res = self.calculate_claim_trust(claim=claim_text, topic_id=t_id)
            claim_results.append(res)
            if res.evidence_relevance >= 0.25 and res.predicted_label != "INSUFFICIENT_EVIDENCE":
                covered_claims_count += 1

        evidence_coverage = round(covered_claims_count / len(claims), 4)

        # Base aggregated content score (average of claim trust scores)
        avg_claim_trust = sum(c.trust_score for c in claim_results) / len(claim_results)

        # Penalty check: If ANY claim is contradicted, cap maximum content score
        has_contradiction = any(c.predicted_label == "CONTRADICTED" for c in claim_results)

        # Adjust score by coverage factor
        coverage_multiplier = 0.70 + (0.30 * evidence_coverage)
        content_score = avg_claim_trust * coverage_multiplier

        if has_contradiction:
            content_score = min(39.0, content_score)

        content_score = round(max(0.0, min(100.0, content_score)), 1)

        # Assign Trust Status Band
        if content_score >= 90.0:
            trust_status = "HIGH_TRUST"
        elif content_score >= 70.0:
            trust_status = "MODERATE_TRUST"
        elif content_score >= 40.0:
            trust_status = "LOW_TRUST"
        else:
            trust_status = "VERY_LOW_TRUST"

        # Generate Content Rationale
        if trust_status == "HIGH_TRUST":
            summary_exp = f"TrustScore: {content_score}/100 ({trust_status}). Content claims are strongly supported by high-authority evidence with no contradictions."
        elif trust_status == "MODERATE_TRUST":
            summary_exp = f"TrustScore: {content_score}/100 ({trust_status}). Content claims are supported by reference evidence with moderate coverage."
        elif has_contradiction:
            summary_exp = f"TrustScore: {content_score}/100 ({trust_status}). Content contains at least one contradicted claim verified against ground-truth evidence."
        else:
            summary_exp = f"TrustScore: {content_score}/100 ({trust_status}). Evidence coverage is limited or insufficient to verify all content claims."

        limitations_list = [
            "TrustScore is an explainable MVP heuristic for estimating evidence-backed content reliability.",
            "It is not a scientifically validated measure of absolute truth.",
            "Evaluated against reference evidence available in evidence.csv."
        ]

        return ContentTrustResult(
            content_id=c_id,
            title=title,
            trust_score=content_score,
            trust_status=trust_status,
            evidence_coverage=evidence_coverage,
            claims_evaluated=len(claims),
            claim_results=claim_results,
            explanation=summary_exp,
            limitations=limitations_list
        )

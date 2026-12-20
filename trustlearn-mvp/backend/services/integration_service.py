"""M6 Integration Layer Service (PS-2 + PS-4).

Combines independent Personalization Engine (PS-4) signals and 
Verification & TrustScore Engine (PS-2) signals into a transparent, 
explainable decision state without merging or coupling scoring formulas.

ANTI-DATA-LEAKAGE GUARANTEE:
This service strictly depends on PS-4 and PS-2 production services.
It DOES NOT load, read, or reference datasets/verification_benchmark.csv or expected_label.
"""

from typing import Optional
from backend.schemas.integration import (
    IntegrationRequest,
    IntegrationResult,
    IntegrationDecision,
    PersonalizationSignalSummary,
    TrustSignalSummary
)
from backend.schemas.trustscore import ContentTrustRequest
from backend.services.personalization_service import PersonalizationService
from backend.services.trustscore_service import TrustScoreService


class IntegrationService:
    """Service implementing the transparent M6 integration layer."""

    def __init__(
        self,
        personalization_service: Optional[PersonalizationService] = None,
        trustscore_service: Optional[TrustScoreService] = None
    ) -> None:
        self.p_service = personalization_service or PersonalizationService()
        self.t_service = trustscore_service or TrustScoreService()

    def evaluate_integration(self, request: IntegrationRequest) -> IntegrationResult:
        """Evaluates candidate content across PS-4 and PS-2, returning a transparent integration state."""
        # 1. Execute PS-4 Personalization Engine for candidate content
        p_item = self.p_service.evaluate_content_by_id(
            student_id=request.student_id,
            content_id=request.content_id
        )

        # 2. Execute PS-2 TrustScore Engine for candidate content & claims
        t_req = ContentTrustRequest(
            content_id=request.content_id,
            claims=request.claims,
            topic_id=p_item.topic_id
        )
        t_result = self.t_service.calculate_content_trust(t_req)

        # 3. Decision Model Evaluation
        p_score = p_item.personalization_score
        t_score = t_result.trust_score
        t_status = t_result.trust_status

        high_p = p_score >= 0.70
        high_t = (t_score >= 70.0) and (t_status in {"HIGH_TRUST", "MODERATE_TRUST"})
        
        has_contradiction = any(
            (c.predicted_label == "CONTRADICTED" or c.contradiction_penalty > 0.0) for c in t_result.claim_results
        )
        no_claims = (t_status == "CLAIM_DATA_UNAVAILABLE") or (t_result.claims_evaluated == 0)


        # Decision State Vocabulary & Explanations
        if no_claims:
            state = "CLAIM_DATA_UNAVAILABLE"
            basis = f"Personalization Score: {p_score:.4f}, but factual claims data is unavailable."
            explanation = (
                f"Content is personalized for {request.student_id} (Personalization Score: {p_score:.4f}), "
                f"but content trustworthiness cannot be verified because no explicit claim data is available."
            )
        elif has_contradiction:
            state = "CONTRADICTION_WARNING"
            basis = f"Critical Warning: Contradicted claim detected in PS-2 (TrustScore: {t_score:.1f}/100)."
            explanation = (
                f"Critical Warning: Although personalization score is {p_score:.4f}, this content contains "
                f"factually contradicted assertions verified against ground-truth evidence. Personalization MUST NOT override reliability warnings."
            )
        elif high_p and high_t:
            state = "READY"
            basis = f"High Personalization ({p_score:.4f}) + High Trust ({t_score:.1f}/100)."
            explanation = (
                f"Content is highly suitable for student {request.student_id} (Personalization Score: {p_score:.4f}) "
                f"and verified as factually reliable (TrustScore: {t_score:.1f}/100)."
            )
        elif high_p and not high_t:
            state = "PERSONALIZED_LOW_TRUST"
            basis = f"High Personalization ({p_score:.4f}) + Low/Unverified Trust ({t_score:.1f}/100)."
            explanation = (
                f"Caution: Content matches student learning needs (Personalization Score: {p_score:.4f}), "
                f"but its factual reliability is low or unverified (TrustScore: {t_score:.1f}/100). Personalization does not override trust concerns."
            )
        elif not high_p and high_t:
            state = "TRUSTED_LOW_PERSONALIZATION"
            basis = f"Low Personalization ({p_score:.4f}) + High Trust ({t_score:.1f}/100)."
            explanation = (
                f"Content is factually reliable (TrustScore: {t_score:.1f}/100), but has low pedagogical "
                f"alignment for student {request.student_id}'s current mastery state (Personalization Score: {p_score:.4f})."
            )
        else:  # low_p and low_t
            state = "LOW_PERSONALIZATION_LOW_TRUST"
            basis = f"Low Personalization ({p_score:.4f}) + Low Trust ({t_score:.1f}/100)."
            explanation = (
                f"Content exhibits low pedagogical suitability (Personalization Score: {p_score:.4f}) "
                f"and low factual reliability (TrustScore: {t_score:.1f}/100)."
            )

        # 4. Construct Output Schema
        return IntegrationResult(
            student_id=request.student_id,
            content_id=request.content_id,
            title=p_item.title,
            topic_id=p_item.topic_id,
            topic_name=p_item.topic_name,
            content_type=p_item.content_type,
            personalization=PersonalizationSignalSummary(
                score=p_score,
                factors=p_item.factors,
                explanation=p_item.reason
            ),
            trust=TrustSignalSummary(
                score=t_score,
                status=t_status,
                evidence_coverage=t_result.evidence_coverage,
                claims_evaluated=t_result.claims_evaluated,
                claim_results=t_result.claim_results,
                explanation=t_result.explanation
            ),
            integration=IntegrationDecision(
                status=state,
                decision_basis=basis,
                explanation=explanation
            )
        )

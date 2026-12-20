"""M7 Final Ranking Engine Service (PS-4 + PS-2 + M6 Integration).

Ranks multiple candidate learning resources for a student using deterministic,
safety-first evaluation of Personalization Score, TrustScore, and M6 Integration States.

ANTI-DATA-LEAKAGE GUARANTEE:
This service strictly consumes outputs from M6 IntegrationService (and indirectly PS-4/PS-2).
It DOES NOT load, read, or reference datasets/verification_benchmark.csv or expected_label.
"""

from typing import Dict, List, Optional
from backend.schemas.ranking import (
    CandidateInput,
    RankingRequest,
    RankedResource,
    RankingResponse
)
from backend.schemas.integration import IntegrationRequest
from backend.services.integration_service import IntegrationService


# Transparent Weight Configuration for Base Ranking Score
RANKING_WEIGHTS: Dict[str, float] = {
    "personalization": 0.50,
    "trust": 0.50
}

# Transparent Safety Penalties Subtracted Based on M6 Integration States
SAFETY_PENALTIES: Dict[str, float] = {
    "CONTRADICTION_WARNING": 0.80,
    "PERSONALIZED_LOW_TRUST": 0.25,
    "LOW_PERSONALIZATION_LOW_TRUST": 0.35,
    "CLAIM_DATA_UNAVAILABLE": 0.15,
    "TRUSTED_LOW_PERSONALIZATION": 0.0,
    "READY": 0.0
}


class InvalidTopKError(Exception):
    """Raised when top_k parameter is invalid in ranking request."""
    pass


class RankingService:
    """Service implementing deterministic safety-first multi-resource candidate ranking."""

    def __init__(self, integration_service: Optional[IntegrationService] = None) -> None:
        self.i_service = integration_service or IntegrationService()
        self.weights = RANKING_WEIGHTS
        self.penalties = SAFETY_PENALTIES

    def rank_candidates(self, request: RankingRequest) -> RankingResponse:
        """Evaluates and ranks candidate learning resources for a student."""
        if request.top_k is not None and request.top_k < 1:
            raise InvalidTopKError("top_k must be a positive integer greater than or equal to 1.")

        student_id = request.student_id
        candidate_inputs = []
        seen_content_ids = set()
        for candidate in request.candidates:
            if candidate.content_id in seen_content_ids:
                continue
            seen_content_ids.add(candidate.content_id)
            candidate_inputs.append(candidate)

        evaluated_resources: List[RankedResource] = []

        for candidate in candidate_inputs:
            c_id = candidate.content_id
            claims = candidate.claims or []

            # 1. Obtain M6 Integration Result (which calls PS-4 and PS-2)
            i_req = IntegrationRequest(
                student_id=student_id,
                content_id=c_id,
                claims=claims
            )
            i_res = self.i_service.evaluate_integration(i_req)

            p_score = i_res.personalization.score
            t_score = i_res.trust.score
            i_status = i_res.integration.status

            # 2. Normalize Scores (Personalization: 0-1, Trust: 0-1)
            norm_p = p_score
            norm_t = round(t_score / 100.0, 4)

            # 3. Calculate Base Ranking Score
            base_score = round(
                norm_p * self.weights["personalization"] + norm_t * self.weights["trust"],
                4
            )

            # 4. Apply Safety Penalties based on M6 Integration State
            penalty = self.penalties.get(i_status, 0.0)
            
            # Special check: If TrustScore status is VERY_LOW_TRUST without explicit contradiction penalty in map
            if i_res.trust.status == "VERY_LOW_TRUST" and i_status != "CONTRADICTION_WARNING":
                penalty = max(penalty, 0.30)

            final_ranking_score = round(max(0.0, base_score - penalty), 4)

            # 5. Generate Rationale Rationale
            ranking_reason = self._generate_ranking_reason(
                student_id=student_id,
                content_id=c_id,
                p_score=p_score,
                t_score=t_score,
                i_status=i_status,
                base_score=base_score,
                penalty=penalty,
                final_score=final_ranking_score
            )

            evaluated_resources.append(
                RankedResource(
                    rank=0,  # Assigned after sorting
                    content_id=c_id,
                    title=i_res.title,
                    topic_id=i_res.topic_id,
                    topic_name=i_res.topic_name,
                    content_type=i_res.content_type,
                    personalization_score=p_score,
                    trust_score=t_score,
                    integration_status=i_status,
                    ranking_score=final_ranking_score,
                    safety_penalty_applied=penalty,
                    ranking_reason=ranking_reason,
                    integration_detail=i_res
                )
            )

        # 6. Deterministic Tie-Breaking & Sorting
        # Sort keys:
        # 1. ranking_score descending (-r.ranking_score)
        # 2. trust_score descending (-r.trust_score)
        # 3. personalization_score descending (-r.personalization_score)
        # 4. content_id ascending (r.content_id)
        evaluated_resources.sort(
            key=lambda r: (-r.ranking_score, -r.trust_score, -r.personalization_score, r.content_id)
        )

        # 7. Assign Ranks (1-indexed)
        for idx, res in enumerate(evaluated_resources, start=1):
            res.rank = idx

        # 8. Filter by top_k if specified
        if request.top_k is not None:
            final_ranked_list = evaluated_resources[:request.top_k]
        else:
            final_ranked_list = evaluated_resources

        policy_summary = (
            "Deterministic Safety-First Ranking Policy: "
            "Base Score = 0.50 * Personalization + 0.50 * (TrustScore / 100). "
            "Safety Penalties: CONTRADICTION_WARNING (-0.80), PERSONALIZED_LOW_TRUST (-0.25), "
            "LOW_PERSONALIZATION_LOW_TRUST (-0.35), CLAIM_DATA_UNAVAILABLE (-0.15). "
            "Tie-breaker: Ranking Score -> TrustScore -> Personalization Score -> Content ID (asc)."
        )

        return RankingResponse(
            student_id=student_id,
            total_candidates_evaluated=len(candidate_inputs),
            ranked_resources=final_ranked_list,
            ranking_policy_summary=policy_summary
        )

    def _generate_ranking_reason(
        self,
        student_id: str,
        content_id: str,
        p_score: float,
        t_score: float,
        i_status: str,
        base_score: float,
        penalty: float,
        final_score: float
    ) -> str:
        """Constructs a deterministic rationale explaining the candidate's ranking calculation."""
        if i_status == "CONTRADICTION_WARNING":
            return (
                f"Ranked lowest (score: {final_score:.4f}) due to CONTRADICTION_WARNING safety gate. "
                f"Severe penalty (-{penalty:.2f}) applied because content contains factually contradicted assertions. "
                f"Personalization ({p_score:.4f}) does not override factual contradiction."
            )
        elif i_status == "PERSONALIZED_LOW_TRUST":
            return (
                f"Ranked at score {final_score:.4f} (Base: {base_score:.4f}, Penalty: -{penalty:.2f}). "
                f"High personalization ({p_score:.4f}) for {student_id}, but reliability concern "
                f"(TrustScore: {t_score:.1f}/100) limits final recommendation priority."
            )
        elif i_status == "TRUSTED_LOW_PERSONALIZATION":
            return (
                f"Ranked at score {final_score:.4f} (Base: {base_score:.4f}). "
                f"Factually reliable (TrustScore: {t_score:.1f}/100), but has low pedagogical "
                f"relevance for student's current mastery state (Personalization: {p_score:.4f})."
            )
        elif i_status == "CLAIM_DATA_UNAVAILABLE":
            return (
                f"Ranked at score {final_score:.4f} (Base: {base_score:.4f}, Penalty: -{penalty:.2f}). "
                f"Uncertainty penalty applied because explicit factual claim data was unavailable."
            )
        elif i_status == "LOW_PERSONALIZATION_LOW_TRUST":
            return (
                f"Ranked low (score: {final_score:.4f}, Base: {base_score:.4f}, Penalty: -{penalty:.2f}). "
                f"Exhibits both low pedagogical relevance ({p_score:.4f}) and low factual reliability ({t_score:.1f}/100)."
            )
        else:  # READY
            return (
                f"Top recommendation eligibility (score: {final_score:.4f}). "
                f"High pedagogical alignment (Personalization: {p_score:.4f}) and verified factual reliability (TrustScore: {t_score:.1f}/100)."
            )

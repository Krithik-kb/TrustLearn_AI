"""Official POST /api/v1/recommend API endpoint adapter (PS-4 + PS-2 safety-aware ranking)."""

from datetime import datetime, timezone
import logging
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from backend.auth.dependencies import (
    AuthenticatedSession,
    enforce_student_access,
    require_csrf,
)
from backend.schemas.api_v1 import RecommendRequest, RecommendResponse, RecommendationItemV1
from backend.schemas.ranking import CandidateInput, RankingRequest
from backend.db.repositories import save_recommendation_history
from backend.services.personalization_service import (
    ContentNotFoundError,
    InvalidTopKError,
    PersonalizationService,
    StudentNotFoundError,
)
from backend.services.ranking_service import RankingService

router = APIRouter(prefix="/recommend", tags=["Personalization Engine (PS-4 Official V1)"])
logger = logging.getLogger(__name__)
p_service = PersonalizationService()
r_service = RankingService()


@router.post("", response_model=RecommendResponse)
def post_recommend_v1(
    request: RecommendRequest,
    session: AuthenticatedSession = Depends(require_csrf),
) -> RecommendResponse:
    """Official POST /api/v1/recommend endpoint applying PS-4 personalization and PS-2 safety-aware ranking."""
    if not request.student_id or not request.student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    student_id = request.student_id.strip()
    enforce_student_access(session, student_id)

    current_topic: Optional[str] = None
    if request.context and request.context.current_topic:
        current_topic = request.context.current_topic

    try:
        # 1. Compute context-aware PS-4 personalization scores across the FULL catalogue (no top_k=50 truncation)
        p_response = p_service.get_recommendations(
            student_id=student_id,
            top_k=None,
            context_topic=current_topic,
        )
        p_map: Dict[str, tuple[float, str]] = {
            item.content_id: (item.personalization_score, item.reason)
            for item in p_response.recommendations
        }

        scored_items: List[RecommendationItemV1] = []

        # 2. When caller supplies explicit candidates (with optional claims), apply full PS-2 safety + M7 ranking.
        #    When omitted (default PS-4 catalogue recommendation), do not apply an arbitrary universal
        #    CLAIM_DATA_UNAVAILABLE (-0.15) penalty for absent optional claims.
        if request.candidates is not None and len(request.candidates) > 0:
            ranking_res = r_service.rank_candidates(
                RankingRequest(
                    student_id=student_id,
                    candidates=request.candidates,
                    top_k=None,
                )
            )

            for ranked in ranking_res.ranked_resources:
                if current_topic and ranked.content_id in p_map:
                    ctx_p, ctx_reason = p_map[ranked.content_id]
                    norm_t = round(ranked.trust_score / 100.0, 4)
                    base_score = round(ctx_p * r_service.weights["personalization"] + norm_t * r_service.weights["trust"], 4)
                    final_score = round(max(0.0, base_score - ranked.safety_penalty_applied), 4)
                    reason = f"{ctx_reason} | {ranked.ranking_reason}"
                else:
                    final_score = ranked.ranking_score
                    reason = ranked.ranking_reason

                scored_items.append(
                    RecommendationItemV1(
                        content_id=ranked.content_id,
                        title=ranked.title,
                        score=final_score,
                        reason=reason,
                    )
                )
        else:
            for item in p_response.recommendations:
                scored_items.append(
                    RecommendationItemV1(
                        content_id=item.content_id,
                        title=item.title,
                        score=item.personalization_score,
                        reason=item.reason,
                    )
                )

        scored_items.sort(key=lambda item: (-item.score, item.content_id))
        final_items = scored_items[: request.top_k]

        recommendations_payload = [
            {
                "content_id": item.content_id,
                "title": item.title,
                "score": item.score,
                "reason": item.reason,
            }
            for item in final_items
        ]
        save_recommendation_history(
            student_id=student_id,
            recommendations=recommendations_payload,
            top_k=request.top_k,
            context_topic_id=current_topic,
        )

        return RecommendResponse(
            student_id=p_response.student_id,
            generated_at=datetime.now(timezone.utc).isoformat(),
            recommendations=final_items,
        )
    except StudentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ContentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidTopKError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Unhandled error in POST /api/v1/recommend")
        raise HTTPException(status_code=500, detail="Internal recommendation engine error.")

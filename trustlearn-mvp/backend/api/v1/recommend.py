"""Official POST /api/v1/recommend API endpoint adapter."""

from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from backend.schemas.api_v1 import RecommendRequest, RecommendResponse, RecommendationItemV1
from backend.services.personalization_service import (
    PersonalizationService,
    StudentNotFoundError,
    InvalidTopKError
)

router = APIRouter(prefix="/recommend", tags=["Personalization Engine (PS-4 Official V1)"])
p_service = PersonalizationService()


@router.post("", response_model=RecommendResponse)
def post_recommend_v1(request: RecommendRequest) -> RecommendResponse:
    """Official POST /api/v1/recommend endpoint for PS-4 personalized learning recommendations."""
    if not request.student_id or not request.student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")

    current_topic: str = None
    if request.context and request.context.current_topic:
        current_topic = request.context.current_topic

    try:
        p_response = p_service.get_recommendations(
            student_id=request.student_id.strip(),
            top_k=request.top_k,
            context_topic=current_topic
        )

        rec_items = [
            RecommendationItemV1(
                content_id=item.content_id,
                title=item.title,
                score=item.personalization_score,
                reason=item.reason
            )
            for item in p_response.recommendations
        ]

        now_iso = datetime.now(timezone.utc).isoformat()

        return RecommendResponse(
            student_id=p_response.student_id,
            generated_at=now_iso,
            recommendations=rec_items
        )
    except StudentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidTopKError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal recommendation engine error: {str(e)}")

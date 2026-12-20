"""FastAPI router for Personalization Engine (PS-4) endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, Path
from pydantic import BaseModel, Field
from backend.auth.dependencies import (
    AuthenticatedSession,
    enforce_student_access,
    get_current_session,
    require_csrf,
)
from backend.schemas.personalization import PersonalizationResponse
from backend.services.personalization_service import (
    PersonalizationService,
    StudentNotFoundError,
    InvalidTopKError
)

router = APIRouter(prefix="/recommendations", tags=["Personalization Engine"])
service = PersonalizationService()


class RecommendationRequest(BaseModel):
    """Payload model for POST recommendation requests."""
    student_id: str = Field(..., json_schema_extra={"example": "STU_001"}, description="Student ID")
    top_k: int = Field(5, ge=1, le=50, description="Number of recommendations to return")



@router.get("/{student_id}", response_model=PersonalizationResponse)
def get_recommendations_by_student_id(
    student_id: str = Path(..., description="Target Student ID (e.g., STU_001)"),
    top_k: int = Query(5, ge=1, le=50, description="Number of recommendations (top_k)"),
    session: AuthenticatedSession = Depends(get_current_session),
) -> PersonalizationResponse:
    """Retrieve personalized, explainable learning recommendations for a student by student_id."""
    enforce_student_access(session, student_id)
    try:
        return service.get_recommendations(student_id=student_id, top_k=top_k)
    except StudentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidTopKError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal personalization engine error: {str(e)}")


@router.post("", response_model=PersonalizationResponse)
def post_recommendations(
    request: RecommendationRequest,
    session: AuthenticatedSession = Depends(require_csrf),
) -> PersonalizationResponse:
    """POST endpoint to request personalized recommendations for a student."""
    enforce_student_access(session, request.student_id)
    try:
        return service.get_recommendations(student_id=request.student_id, top_k=request.top_k)
    except StudentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidTopKError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal personalization engine error: {str(e)}")

"""FastAPI router for TrustScore Engine (PS-2 Reliability Scoring) endpoints."""

from fastapi import APIRouter, HTTPException
from backend.schemas.trustscore import ContentTrustRequest, ContentTrustResult
from backend.services.trustscore_service import TrustScoreService

router = APIRouter(prefix="/trustscore", tags=["TrustScore Engine"])
service = TrustScoreService()


@router.post("", response_model=ContentTrustResult)
def evaluate_trustscore_endpoint(request: ContentTrustRequest) -> ContentTrustResult:
    """POST endpoint to calculate a deterministic, evidence-backed TrustScore for learning content or claims."""
    try:
        return service.calculate_content_trust(request=request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal TrustScore engine error: {str(e)}")

"""FastAPI router for TrustScore Engine (PS-2 Reliability Scoring) endpoints."""

import logging
from fastapi import APIRouter, HTTPException, Request
from backend.schemas.trustscore import ContentTrustRequest, ContentTrustResult
from backend.services.trustscore_service import TrustScoreService
from backend.utils.rate_limiter import get_client_ip, verify_rate_limiter

router = APIRouter(prefix="/trustscore", tags=["TrustScore Engine"])
logger = logging.getLogger(__name__)
service = TrustScoreService()


@router.post("", response_model=ContentTrustResult)
def evaluate_trustscore_endpoint(
    request: ContentTrustRequest,
    http_request: Request,
) -> ContentTrustResult:
    """POST endpoint to calculate a deterministic, evidence-backed TrustScore for learning content or claims."""
    verify_rate_limiter.check(get_client_ip(http_request))
    try:
        return service.calculate_content_trust(request=request)
    except Exception:
        logger.exception("Unhandled error in POST /trustscore")
        raise HTTPException(status_code=500, detail="Internal TrustScore engine error.")

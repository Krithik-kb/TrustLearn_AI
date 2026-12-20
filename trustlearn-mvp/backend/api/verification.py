"""FastAPI router for Verification Engine (PS-2 Baseline) endpoints."""

import logging
from fastapi import APIRouter, HTTPException, Request
from backend.schemas.verification import VerificationRequest, VerificationResponse
from backend.services.verification_service import VerificationService
from backend.utils.rate_limiter import get_client_ip, verify_rate_limiter

router = APIRouter(prefix="/verify", tags=["Verification Engine"])
logger = logging.getLogger(__name__)
service = VerificationService()


@router.post("", response_model=VerificationResponse)
def verify_claim_endpoint(
    request: VerificationRequest,
    http_request: Request,
) -> VerificationResponse:
    """POST endpoint to verify a factual statement or claim against reference evidence."""
    verify_rate_limiter.check(get_client_ip(http_request))
    if not request.claim or not request.claim.strip():
        raise HTTPException(status_code=400, detail="Claim text must not be empty.")

    try:
        return service.verify_claim(claim=request.claim, topic_id=request.topic_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Unhandled error in legacy POST /verify")
        raise HTTPException(status_code=500, detail="Internal verification engine error.")

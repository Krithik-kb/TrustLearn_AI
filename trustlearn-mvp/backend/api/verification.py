"""FastAPI router for Verification Engine (PS-2 Baseline) endpoints."""

from fastapi import APIRouter, HTTPException
from backend.schemas.verification import VerificationRequest, VerificationResponse
from backend.services.verification_service import VerificationService

router = APIRouter(prefix="/verify", tags=["Verification Engine"])
service = VerificationService()


@router.post("", response_model=VerificationResponse)
def verify_claim_endpoint(request: VerificationRequest) -> VerificationResponse:
    """POST endpoint to verify a factual statement or claim against reference evidence."""
    if not request.claim or not request.claim.strip():
        raise HTTPException(status_code=400, detail="Claim text must not be empty.")

    try:
        return service.verify_claim(claim=request.claim, topic_id=request.topic_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal verification engine error: {str(e)}")

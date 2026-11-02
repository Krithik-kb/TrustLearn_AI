"""Official POST /api/v1/verify API endpoint adapter for PS-2."""

from fastapi import APIRouter, HTTPException
from backend.schemas.api_v1 import VerifyRequestV1, VerifyResponseV1
from backend.services.ps2_analysis_service import PS2AnalysisService

router = APIRouter(prefix="/verify", tags=["Verification & Reliability (PS-2 Official V1)"])
ps2_service = PS2AnalysisService()


@router.post("", response_model=VerifyResponseV1)
def post_verify_v1(request: VerifyRequestV1) -> VerifyResponseV1:
    """Official POST /api/v1/verify endpoint for AI hallucination detection & reliability scoring."""
    if not request.response_text or not request.response_text.strip():
        raise HTTPException(status_code=400, detail="response_text must be a non-empty string.")

    try:
        return ps2_service.analyze_response(request=request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal verification engine error: {str(e)}")

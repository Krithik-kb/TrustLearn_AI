"""FastAPI router for M6 Integration Layer endpoints."""

from fastapi import APIRouter, HTTPException
from backend.schemas.integration import IntegrationRequest, IntegrationResult
from backend.services.integration_service import IntegrationService
from backend.services.personalization_service import StudentNotFoundError, ContentNotFoundError

router = APIRouter(prefix="/integrate", tags=["Integration Layer (M6)"])
service = IntegrationService()


@router.post("", response_model=IntegrationResult)
def evaluate_integration_endpoint(request: IntegrationRequest) -> IntegrationResult:
    """POST endpoint to evaluate candidate learning content across PS-4 Personalization and PS-2 TrustScore engines."""
    try:
        return service.evaluate_integration(request=request)
    except StudentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ContentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal integration layer error: {str(e)}")

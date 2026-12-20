"""FastAPI router for M7 Final Ranking Engine endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from backend.auth.dependencies import (
    AuthenticatedSession,
    enforce_student_access,
    require_csrf,
)
from backend.schemas.ranking import RankingRequest, RankingResponse
from backend.services.ranking_service import RankingService, InvalidTopKError
from backend.services.personalization_service import StudentNotFoundError, ContentNotFoundError

router = APIRouter(prefix="/rank", tags=["Ranking Engine (M7)"])
service = RankingService()


@router.post("", response_model=RankingResponse)
def rank_candidates_endpoint(
    request: RankingRequest,
    session: AuthenticatedSession = Depends(require_csrf),
) -> RankingResponse:
    """POST endpoint to evaluate and rank multiple candidate learning resources for a student."""
    enforce_student_access(session, request.student_id)
    try:
        return service.rank_candidates(request=request)
    except StudentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ContentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidTopKError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal ranking engine error: {str(e)}")

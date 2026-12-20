"""Authenticated student-isolated Retrieval-Grounded Verified AI Tutor endpoints."""

import logging
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status as http_status
from backend.auth.dependencies import (
    AuthenticatedSession,
    enforce_student_access,
    get_current_session,
    require_csrf,
)
from backend.db.repositories import (
    StudentNotFoundDBError,
    clear_tutor_messages,
    list_tutor_messages,
)
from backend.db.seed import ensure_database_seeded
from backend.schemas.api_v1 import (
    TutorHistoryResponseV1,
    TutorMessageItemV1,
    TutorMessageRequestV1,
    TutorMessageResponseV1,
)
from backend.services.tutor_service import RetrievalVerifiedTutorService

router = APIRouter(prefix="/students", tags=["Verified AI Tutor (API v1)"])
logger = logging.getLogger(__name__)
tutor_service = RetrievalVerifiedTutorService()


@router.get("/{student_id}/tutor/messages", response_model=TutorHistoryResponseV1)
def get_tutor_messages_v1(
    student_id: str = Path(..., description="Target student identifier"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: AuthenticatedSession = Depends(get_current_session),
) -> TutorHistoryResponseV1:
    """Return persisted tutor conversation history for the authenticated student."""
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        total, rows = list_tutor_messages(student_id=student_id.strip(), limit=limit, offset=offset)
    except StudentNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return TutorHistoryResponseV1(
        student_id=student_id.strip(),
        total=total,
        limit=limit,
        offset=offset,
        messages=[TutorMessageItemV1(**r) for r in rows],
    )


@router.post(
    "/{student_id}/tutor/messages",
    response_model=TutorMessageResponseV1,
    status_code=http_status.HTTP_201_CREATED,
)
def post_tutor_message_v1(
    payload: TutorMessageRequestV1,
    student_id: str = Path(..., description="Target student identifier"),
    session: AuthenticatedSession = Depends(require_csrf),
) -> TutorMessageResponseV1:
    """Submit a student question, generate a retrieval-grounded response, and verify before display."""
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        result = tutor_service.respond_to_student(
            student_id=student_id.strip(),
            message=payload.message,
            topic_id=payload.topic_id,
            intent=payload.intent,
            idempotency_key=payload.idempotency_key,
        )
    except StudentNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        logger.exception("Unhandled error in POST /api/v1/students/%s/tutor/messages", student_id)
        raise HTTPException(status_code=500, detail="Internal AI assistant error.")
    return TutorMessageResponseV1(**result)


@router.delete("/{student_id}/tutor/messages")
def delete_tutor_messages_v1(
    student_id: str = Path(..., description="Target student identifier"),
    session: AuthenticatedSession = Depends(require_csrf),
) -> dict:
    """Clear persisted tutor conversation history for the authenticated student."""
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        deleted = clear_tutor_messages(student_id=student_id.strip())
    except StudentNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"student_id": student_id.strip(), "deleted": deleted}

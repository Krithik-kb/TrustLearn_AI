"""Official /api/v1/topics endpoints for curated topic assessment questions."""

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from backend.auth.dependencies import AuthenticatedSession, get_current_session
from backend.db.repositories import TopicNotFoundDBError, list_topic_questions
from backend.db.seed import ensure_database_seeded
from backend.schemas.api_v1 import TopicQuestionItemV1, TopicQuestionsResponseV1

router = APIRouter(prefix="/topics", tags=["Topics & Questions (API v1)"])


@router.get("/{topic_id}/questions", response_model=TopicQuestionsResponseV1)
def get_topic_questions_v1(
    topic_id: str = Path(..., description="Target topic identifier (e.g., TOPIC_001)"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of questions to return"),
    _session: AuthenticatedSession = Depends(get_current_session),
) -> TopicQuestionsResponseV1:
    """Return assessment questions for a topic without exposing correct answers."""
    if not topic_id or not topic_id.strip():
        raise HTTPException(status_code=400, detail="topic_id must be a non-empty string.")
    ensure_database_seeded()
    try:
        topic_name, questions = list_topic_questions(topic_id=topic_id.strip(), limit=limit)
    except TopicNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal error while retrieving topic questions.")

    return TopicQuestionsResponseV1(
        topic_id=topic_id.strip(),
        topic_name=topic_name,
        total=len(questions),
        questions=[TopicQuestionItemV1(**q) for q in questions],
    )

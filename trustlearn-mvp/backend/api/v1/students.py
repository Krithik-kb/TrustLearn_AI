"""Official /api/v1/students endpoints (profile listing, mastery, learning progress, engagement events).

Protected by server-managed HttpOnly session authentication, CSRF protection on state-changing
methods, and role-based access control (students access only their own records; admins access
administrative student data).
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status as http_status
from backend.auth.dependencies import (
    AuthenticatedSession,
    enforce_student_access,
    get_current_session,
    require_admin,
    require_csrf,
)
from backend.db.repositories import (
    ContentNotFoundDBError,
    ProgressNotFoundDBError,
    StudentNotFoundDBError,
    TopicNotFoundDBError,
    create_engagement_event,
    get_student_by_id_db,
    get_student_learning_streak,
    get_student_performance_db,
    grade_and_submit_student_assessment,
    list_engagement_events,
    list_student_assessments,
    list_student_progress,
    list_recommendation_history,
    list_student_goals,
    list_students,
    list_topics_db,
    patch_student_progress,
    submit_student_assessment,
    upsert_student_goal,
    upsert_student_progress,
)
from backend.db.seed import ensure_database_seeded
from backend.schemas.api_v1 import (
    AssessmentListResponseV1,
    AssessmentRecordV1,
    AssessmentSubmitRequestV1,
    EngagementEventCreateRequestV1,
    EngagementEventItemV1,
    EngagementEventListResponseV1,
    EngagementEventType,
    LearningProgressItemV1,
    LearningProgressListResponseV1,
    MasteryResponse,
    ProgressPatchRequestV1,
    ProgressStatus,
    ProgressUpsertRequestV1,
    RecommendationHistoryResponseV1,
    StudentListResponseV1,
    StudentGoalListResponseV1,
    StudentGoalUpsertRequestV1,
    StudentStreakResponseV1,
    StudentSummaryV1,
    TopicMasteryItem,
)

router = APIRouter(prefix="/students", tags=["Student Profile & Mastery (PS-4 Official V1)"])


@router.get("", response_model=StudentListResponseV1)
def get_students_list_v1(
    limit: int = Query(50, ge=1, le=200, description="Maximum number of students to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    course: Optional[str] = Query(None, description="Filter by course name"),
    programming_experience: Optional[str] = Query(None, description="Filter by programming experience level"),
    learning_preference: Optional[str] = Query(None, description="Filter by learning preference"),
    search: Optional[str] = Query(None, description="Case-insensitive search by student_id or name"),
    _admin: AuthenticatedSession = Depends(require_admin),
) -> StudentListResponseV1:
    """List students from SQLite with pagination and optional filtering."""
    ensure_database_seeded()
    total, rows = list_students(
        limit=limit,
        offset=offset,
        course=course,
        programming_experience=programming_experience,
        learning_preference=learning_preference,
        search=search,
    )
    return StudentListResponseV1(
        total=total,
        limit=limit,
        offset=offset,
        students=[StudentSummaryV1(**row) for row in rows],
    )


@router.get("/{student_id}/mastery", response_model=MasteryResponse)
def get_student_mastery_v1(
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    session: AuthenticatedSession = Depends(get_current_session),
) -> MasteryResponse:
    """Official GET /api/v1/students/{student_id}/mastery endpoint returning student topic mastery profile."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()

    student = get_student_by_id_db(student_id.strip())
    if not student:
        raise HTTPException(status_code=404, detail=f"Student with ID '{student_id}' not found.")

    topics = {t["topic_id"]: t for t in list_topics_db()}
    perf_records = get_student_performance_db(student_id.strip())

    primary_weaknesses: List[str] = []
    developing_topics: List[str] = []
    mastered_topics: List[str] = []
    mastery_items: List[TopicMasteryItem] = []

    for perf in perf_records:
        t_id = perf["topic_id"]
        t_info = topics.get(t_id, {})
        t_name = t_info.get("topic_name", t_id)
        
        score_val = float(perf.get("assessment_score", 0.0))
        level = perf.get("mastery_level", "weakness")
        attempted = int(perf.get("questions_attempted", 0))
        correct = int(perf.get("questions_correct", 0))

        if level == "weakness":
            primary_weaknesses.append(t_id)
        elif level == "developing":
            developing_topics.append(t_id)
        elif level == "mastery":
            mastered_topics.append(t_id)

        mastery_items.append(
            TopicMasteryItem(
                topic_id=t_id,
                topic_name=t_name,
                assessment_score=score_val,
                mastery_level=level,
                questions_attempted=attempted,
                questions_correct=correct
            )
        )

    return MasteryResponse(
        student_id=student["student_id"],
        student_name=student["name"],
        programming_experience=student.get("programming_experience", "intermediate"),
        learning_preference=student.get("learning_preference", "textual"),
        primary_weaknesses=sorted(primary_weaknesses),
        developing_topics=sorted(developing_topics),
        mastered_topics=sorted(mastered_topics),
        topic_mastery=mastery_items
    )


@router.put("/{student_id}/goals", response_model=StudentGoalListResponseV1)
def upsert_student_goal_v1(
    payload: StudentGoalUpsertRequestV1,
    student_id: str = Path(..., description="Target student identifier"),
    session: AuthenticatedSession = Depends(require_csrf),
) -> StudentGoalListResponseV1:
    """Set or update a persistent goal for a student topic."""
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        upsert_student_goal(
            student_id=student_id,
            topic_id=payload.topic_id.strip(),
            target_score=payload.target_score,
        )
        goals = list_student_goals(student_id)
    except (StudentNotFoundDBError, TopicNotFoundDBError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return StudentGoalListResponseV1(
        student_id=student_id,
        goals=[
            {
                "goal_id": goal["goal_id"],
                "student_id": goal["student_id"],
                "topic_id": goal["topic_id"],
                "topic_name": goal["topic_name"],
                "target_score": goal["target_score"],
                "status": goal["status"],
                "created_at": goal["created_at"],
                "updated_at": goal["updated_at"],
            }
            for goal in goals
        ],
    )


@router.get("/{student_id}/goals", response_model=StudentGoalListResponseV1)
def get_student_goals_v1(
    student_id: str = Path(..., description="Target student identifier"),
    session: AuthenticatedSession = Depends(get_current_session),
) -> StudentGoalListResponseV1:
    """List a student's persisted learning goals."""
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    goals = list_student_goals(student_id)
    return StudentGoalListResponseV1(
        student_id=student_id,
        goals=[
            {
                "goal_id": goal["goal_id"],
                "student_id": goal["student_id"],
                "topic_id": goal["topic_id"],
                "topic_name": goal["topic_name"],
                "target_score": goal["target_score"],
                "status": goal["status"],
                "created_at": goal["created_at"],
                "updated_at": goal["updated_at"],
            }
            for goal in goals
        ],
    )


@router.get("/{student_id}/recommendation-history", response_model=RecommendationHistoryResponseV1)
def get_recommendation_history_v1(
    student_id: str = Path(..., description="Target student identifier"),
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: AuthenticatedSession = Depends(get_current_session),
) -> RecommendationHistoryResponseV1:
    """Return a student's persisted recommendation history."""
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    total, rows = list_recommendation_history(
        student_id=student_id,
        limit=limit,
        offset=offset,
    )
    return RecommendationHistoryResponseV1(
        student_id=student_id,
        total=total,
        limit=limit,
        offset=offset,
        items=[
            {
                "recommendation_id": row["recommendation_id"],
                "student_id": row["student_id"],
                "generated_at": row["generated_at"],
                "context_topic_id": row["context_topic_id"],
                "top_k": row["top_k"],
                "recommendations": row["recommendations"],
            }
            for row in rows
        ],
    )


@router.get("/{student_id}/progress", response_model=LearningProgressListResponseV1)
def get_student_progress_v1(
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    progress_status: Optional[ProgressStatus] = Query(
        None, alias="status", description="Filter by progress status"
    ),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of progress records to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    session: AuthenticatedSession = Depends(get_current_session),
) -> LearningProgressListResponseV1:
    """List persistent learning progress for a student with optional status filtering and pagination."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        total, rows = list_student_progress(
            student_id=student_id.strip(),
            status=progress_status,
            limit=limit,
            offset=offset,
        )
    except StudentNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while retrieving learning progress.")

    return LearningProgressListResponseV1(
        student_id=student_id.strip(),
        total=total,
        limit=limit,
        offset=offset,
        items=[LearningProgressItemV1(**row) for row in rows],
    )


@router.put("/{student_id}/progress/{content_id}", response_model=LearningProgressItemV1)
def put_student_progress_v1(
    payload: ProgressUpsertRequestV1,
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    content_id: str = Path(..., description="Target learning content identifier (e.g., CNT_001)"),
    session: AuthenticatedSession = Depends(require_csrf),
) -> LearningProgressItemV1:
    """Create or update persistent learning progress for a student and content item."""
    if not student_id or not student_id.strip() or not content_id or not content_id.strip():
        raise HTTPException(status_code=400, detail="student_id and content_id must be non-empty strings.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        record = upsert_student_progress(
            student_id=student_id.strip(),
            content_id=content_id.strip(),
            status=payload.status,
            progress_percent=payload.progress_percent,
            time_spent_minutes=payload.time_spent_minutes,
        )
    except (StudentNotFoundDBError, ContentNotFoundDBError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while saving learning progress.")

    return LearningProgressItemV1(**record)


@router.patch("/{student_id}/progress/{content_id}", response_model=LearningProgressItemV1)
def patch_student_progress_v1(
    payload: ProgressPatchRequestV1,
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    content_id: str = Path(..., description="Target learning content identifier (e.g., CNT_001)"),
    session: AuthenticatedSession = Depends(require_csrf),
) -> LearningProgressItemV1:
    """Partially update existing learning progress without overwriting unspecified fields."""
    if not student_id or not student_id.strip() or not content_id or not content_id.strip():
        raise HTTPException(status_code=400, detail="student_id and content_id must be non-empty strings.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        record = patch_student_progress(
            student_id=student_id.strip(),
            content_id=content_id.strip(),
            status=payload.status,
            progress_percent=payload.progress_percent,
            time_spent_minutes=payload.time_spent_minutes,
        )
    except (StudentNotFoundDBError, ContentNotFoundDBError, ProgressNotFoundDBError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while updating learning progress.")

    return LearningProgressItemV1(**record)


@router.post(
    "/{student_id}/engagement-events",
    response_model=EngagementEventItemV1,
    status_code=http_status.HTTP_201_CREATED,
)
def post_student_engagement_event_v1(
    payload: EngagementEventCreateRequestV1,
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    session: AuthenticatedSession = Depends(require_csrf),
) -> EngagementEventItemV1:
    """Append an engagement event record for a student."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        record = create_engagement_event(
            student_id=student_id.strip(),
            event_type=payload.event_type,
            content_id=payload.content_id,
            duration_seconds=payload.duration_seconds,
            metadata=payload.metadata,
        )
    except (StudentNotFoundDBError, ContentNotFoundDBError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while recording engagement event.")

    return EngagementEventItemV1(**record)


@router.get("/{student_id}/engagement-events", response_model=EngagementEventListResponseV1)
def get_student_engagement_events_v1(
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    event_type: Optional[EngagementEventType] = Query(None, description="Filter by event_type"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of events to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    session: AuthenticatedSession = Depends(get_current_session),
) -> EngagementEventListResponseV1:
    """Return paginated engagement event history for a student with optional event-type filtering."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        total, rows = list_engagement_events(
            student_id=student_id.strip(),
            event_type=event_type,
            limit=limit,
            offset=offset,
        )
    except StudentNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while retrieving engagement events.")

    return EngagementEventListResponseV1(
        student_id=student_id.strip(),
        total=total,
        limit=limit,
        offset=offset,
        events=[EngagementEventItemV1(**row) for row in rows],
    )


@router.post(
    "/{student_id}/assessments",
    response_model=AssessmentRecordV1,
    status_code=http_status.HTTP_201_CREATED,
)
def post_student_assessment_v1(
    payload: AssessmentSubmitRequestV1,
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    session: AuthenticatedSession = Depends(require_csrf),
) -> AssessmentRecordV1:
    """Submit a student topic assessment, persist history, and update SQLite mastery."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        record = grade_and_submit_student_assessment(
            student_id=student_id.strip(),
            topic_id=payload.topic_id.strip(),
            answers=[
                {
                    "question_id": ans.question_id.strip(),
                    "selected_option": ans.selected_option,
                }
                for ans in payload.answers
            ],
            content_id=payload.content_id,
            idempotency_key=payload.idempotency_key,
        )
    except (StudentNotFoundDBError, TopicNotFoundDBError, ContentNotFoundDBError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while recording assessment.")

    return AssessmentRecordV1(**record)


@router.get("/{student_id}/assessments", response_model=AssessmentListResponseV1)
def get_student_assessments_v1(
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of assessments to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    session: AuthenticatedSession = Depends(get_current_session),
) -> AssessmentListResponseV1:
    """Return paginated assessment submission history for a student."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        total, rows = list_student_assessments(
            student_id=student_id.strip(),
            limit=limit,
            offset=offset,
        )
    except StudentNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while retrieving assessments.")

    return AssessmentListResponseV1(
        student_id=student_id.strip(),
        total=total,
        limit=limit,
        offset=offset,
        assessments=[AssessmentRecordV1(**row) for row in rows],
    )


@router.get("/{student_id}/streak", response_model=StudentStreakResponseV1)
def get_student_streak_v1(
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)"),
    timezone: str = Query("UTC", description="IANA timezone name (e.g. UTC, Asia/Kolkata)"),
    tz_offset_minutes: Optional[int] = Query(
        None,
        ge=-720,
        le=840,
        description="Optional client UTC offset in minutes (-new Date().getTimezoneOffset())",
    ),
    session: AuthenticatedSession = Depends(get_current_session),
) -> StudentStreakResponseV1:
    """Return persistent, timezone-aware learning streak metrics for a student."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")
    enforce_student_access(session, student_id)
    ensure_database_seeded()
    try:
        data = get_student_learning_streak(
            student_id=student_id.strip(),
            timezone_name=timezone,
            tz_offset_minutes=tz_offset_minutes,
        )
    except StudentNotFoundDBError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Internal persistence error while calculating streak.")

    return StudentStreakResponseV1(**data)

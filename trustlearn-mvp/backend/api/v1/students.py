"""Official GET /api/v1/students/{student_id}/mastery API endpoint."""

from typing import List
from fastapi import APIRouter, HTTPException, Path
from backend.schemas.api_v1 import MasteryResponse, TopicMasteryItem
from backend.utils.dataset_loader import (
    get_student_by_id,
    get_student_performance,
    get_all_topics
)

router = APIRouter(prefix="/students", tags=["Student Profile & Mastery (PS-4 Official V1)"])


@router.get("/{student_id}/mastery", response_model=MasteryResponse)
def get_student_mastery_v1(
    student_id: str = Path(..., description="Target student identifier (e.g., STU_001)")
) -> MasteryResponse:
    """Official GET /api/v1/students/{student_id}/mastery endpoint returning student topic mastery profile."""
    if not student_id or not student_id.strip():
        raise HTTPException(status_code=400, detail="student_id must be a non-empty string.")

    student = get_student_by_id(student_id.strip())
    if not student:
        raise HTTPException(status_code=404, detail=f"Student with ID '{student_id}' not found.")

    topics = get_all_topics()
    perf_records = get_student_performance(student_id.strip())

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

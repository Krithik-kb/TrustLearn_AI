"""Official GET /api/v1/content API endpoint."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from backend.db.repositories import get_content_by_id_db, list_content
from backend.db.seed import ensure_database_seeded
from backend.schemas.api_v1 import ContentItemV1, ContentListResponseV1

router = APIRouter(prefix="/content", tags=["Learning Content (PS-4 Official V1)"])


@router.get("", response_model=ContentListResponseV1)
def get_content_list_v1(
    limit: int = Query(50, ge=1, le=200, description="Maximum number of content items to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    topic_id: Optional[str] = Query(None, description="Filter by topic_id (e.g., TOPIC_001)"),
    content_type: Optional[str] = Query(None, description="Filter by content_type (e.g., article, tutorial)"),
    difficulty: Optional[str] = Query(None, description="Filter by difficulty (e.g., beginner, intermediate)"),
    source_type: Optional[str] = Query(None, description="Filter by source_type"),
    search: Optional[str] = Query(None, description="Case-insensitive search across ID, title, description, objective"),
) -> ContentListResponseV1:
    """List learning content items from SQLite with pagination and optional filtering."""
    ensure_database_seeded()
    total, rows = list_content(
        limit=limit,
        offset=offset,
        topic_id=topic_id,
        content_type=content_type,
        difficulty=difficulty,
        source_type=source_type,
        search=search,
    )
    return ContentListResponseV1(
        total=total,
        limit=limit,
        offset=offset,
        items=[ContentItemV1(**row) for row in rows],
    )


@router.get("/{content_id}", response_model=ContentItemV1)
def get_content_detail_v1(content_id: str) -> ContentItemV1:
    """Fetch a single learning content item by content_id."""
    if not content_id or not content_id.strip():
        raise HTTPException(status_code=400, detail="content_id must be a non-empty string.")
    ensure_database_seeded()
    item = get_content_by_id_db(content_id.strip())
    if not item:
        raise HTTPException(status_code=404, detail=f"Learning content '{content_id}' not found.")
    return ContentItemV1(**item)

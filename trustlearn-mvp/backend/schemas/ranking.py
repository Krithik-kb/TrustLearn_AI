"""Pydantic schemas for Milestone 7 Final Ranking Engine."""

from typing import List, Optional
from pydantic import BaseModel, Field
from backend.schemas.integration import IntegrationResult


class CandidateInput(BaseModel):
    """Input payload for a single candidate learning resource to evaluate and rank."""
    content_id: str = Field(..., description="Unique identifier of candidate learning content.")
    claims: Optional[List[str]] = Field(
        default=None,
        description="Optional list of explicit factual claim strings extracted from or associated with this candidate content."
    )


class RankingRequest(BaseModel):
    """Input payload requesting deterministic ranking across candidate learning resources for a student."""
    student_id: str = Field(..., description="Unique identifier of the target student.")
    candidates: List[CandidateInput] = Field(..., description="List of candidate learning content items to evaluate and rank.")
    top_k: Optional[int] = Field(
        default=None,
        description="Optional limit on the number of top ranked resources returned. Must be >= 1 if specified."
    )


class RankedResource(BaseModel):
    """Schema representing an individually ranked candidate learning resource with transparent signals."""
    rank: int = Field(..., description="1-indexed rank order position (1 is top recommendation).")
    content_id: str = Field(..., description="Unique identifier of learning content.")
    title: Optional[str] = Field(default=None, description="Human-readable content title.")
    topic_id: Optional[str] = Field(default=None, description="Associated topic ID.")
    topic_name: Optional[str] = Field(default=None, description="Associated topic name.")
    content_type: Optional[str] = Field(default=None, description="Learning content format/type.")
    personalization_score: float = Field(..., description="PS-4 Personalization Score [0.0 - 1.0].")
    trust_score: float = Field(..., description="PS-2 TrustScore [0.0 - 100.0].")
    integration_status: str = Field(..., description="M6 Integration Decision State.")
    ranking_score: float = Field(..., description="Deterministic final ranking score [0.0 - 1.0].")
    safety_penalty_applied: float = Field(..., description="Safety penalty subtracted from base score based on integration state.")
    ranking_reason: str = Field(..., description="Deterministic human-readable explanation of ranking score and position.")
    integration_detail: IntegrationResult = Field(..., description="Complete underlying M6 Integration Result payload.")


class RankingResponse(BaseModel):
    """Schema for complete multi-resource ranking response."""
    student_id: str = Field(..., description="Target student ID.")
    total_candidates_evaluated: int = Field(..., description="Total candidate resources processed.")
    ranked_resources: List[RankedResource] = Field(..., description="List of ranked candidate resources ordered by rank.")
    ranking_policy_summary: str = Field(..., description="Summary of ranking weights, safety penalties, and tie-breaking strategy.")

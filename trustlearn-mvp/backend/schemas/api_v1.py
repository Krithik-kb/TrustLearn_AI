"""Pydantic schemas for Official AMYPO API v1 Endpoints."""

from typing import List, Optional
from pydantic import BaseModel, Field


class RecommendContext(BaseModel):
    """Optional contextual metadata for recommendation requests."""
    current_topic: Optional[str] = Field(
        None,
        json_schema_extra={"example": "TOPIC_001"},
        description="Optional active or focus topic identifier (e.g., TOPIC_001 or 'Arrays')"
    )


class RecommendRequest(BaseModel):
    """Official POST /api/v1/recommend request contract."""
    student_id: str = Field(
        ...,
        json_schema_extra={"example": "STU_001"},
        description="Target student identifier"
    )
    top_k: int = Field(
        5,
        ge=1,
        le=50,
        description="Number of recommendations to return (1 <= top_k <= 50)"
    )
    context: Optional[RecommendContext] = Field(
        default=None,
        description="Optional session or topic context"
    )


class RecommendationItemV1(BaseModel):
    """Official individual recommendation item schema."""
    content_id: str = Field(..., description="Unique learning content identifier")
    title: str = Field(..., description="Content title")
    score: float = Field(..., description="Final recommendation score [0.0 - 1.0]")
    reason: str = Field(..., description="Grounded, human-readable rationale")


class RecommendResponse(BaseModel):
    """Official POST /api/v1/recommend response contract."""
    student_id: str = Field(..., description="Target student identifier")
    generated_at: str = Field(..., description="ISO-8601 timestamp when recommendations were generated")
    recommendations: List[RecommendationItemV1] = Field(..., description="List of top_k recommended items")


class TopicMasteryItem(BaseModel):
    """Topic-level student mastery detail."""
    topic_id: str = Field(..., description="Unique topic identifier")
    topic_name: str = Field(..., description="Name of the topic")
    assessment_score: float = Field(..., description="Numerical assessment score (0.0 - 100.0)")
    mastery_level: str = Field(..., description="Mastery classification (weakness, developing, mastery)")
    questions_attempted: int = Field(..., description="Total questions attempted")
    questions_correct: int = Field(..., description="Total questions answered correctly")


class MasteryResponse(BaseModel):
    """Official GET /api/v1/students/{student_id}/mastery response contract."""
    student_id: str = Field(..., description="Student identifier")
    student_name: str = Field(..., description="Student name")
    programming_experience: str = Field(..., description="Student experience level")
    learning_preference: str = Field(..., description="Preferred learning format")
    primary_weaknesses: List[str] = Field(default_factory=list, description="List of weak topic IDs (<60%)")
    developing_topics: List[str] = Field(default_factory=list, description="List of developing topic IDs (60%-79.9%)")
    mastered_topics: List[str] = Field(default_factory=list, description="List of mastered topic IDs (>=80%)")
    topic_mastery: List[TopicMasteryItem] = Field(default_factory=list, description="Detailed per-topic mastery metrics")


from backend.schemas.verification import EvidenceItem


class HealthResponseV1(BaseModel):
    """Official GET /api/v1/health response contract."""
    status: str = Field(..., description="System health status")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="System version")


class VerifyRequestV1(BaseModel):
    """Official POST /api/v1/verify request contract."""
    response_text: str = Field(
        ...,
        min_length=1,
        json_schema_extra={"example": "A stack operates on a Last-In-First-Out (LIFO) order."},
        description="Full AI-generated text response to verify"
    )
    source_context: Optional[str] = Field(
        default=None,
        json_schema_extra={"example": "Official Computer Science Textbook Section 3.2"},
        description="Optional reference text or source documentation provided as context"
    )


class FlaggedSpanV1(BaseModel):
    """Schema for individual flagged text span in AI response."""
    text: str = Field(..., description="Original claim text span")
    start: int = Field(..., ge=0, description="Start character offset in response_text")
    end: int = Field(..., ge=0, description="End character offset in response_text")
    label: str = Field(..., description="Verification classification (CONTRADICTED, PARTIALLY_SUPPORTED, INSUFFICIENT_EVIDENCE)")
    reason: str = Field(..., description="Short explanation of why the span was flagged")
    explanation: str = Field(..., description="Detailed factual explanation")
    evidence: List[EvidenceItem] = Field(default_factory=list, description="Retrieved evidence items supporting or contradicting this span")


class VerifyResponseV1(BaseModel):
    """Official POST /api/v1/verify response contract."""
    reliability_score: float = Field(..., ge=0.0, le=100.0, description="Aggregated reliability score [0.0 - 100.0]")
    hallucination_probability: float = Field(..., ge=0.0, le=1.0, description="Estimated hallucination risk [0.0 - 1.0]")
    confidence: float = Field(..., ge=0.0, le=1.0, description="System evaluation confidence estimate [0.0 - 1.0]")
    factual_consistency: float = Field(..., ge=0.0, le=1.0, description="Factual agreement consistency ratio [0.0 - 1.0]")
    source_credibility: float = Field(..., ge=0.0, le=1.0, description="Average evidence source authority rating [0.0 - 1.0]")
    verdict: str = Field(..., description="Overall trustworthiness classification (trustworthy, partially_reliable, misleading, fabricated, unverifiable)")
    flagged_spans: List[FlaggedSpanV1] = Field(default_factory=list, description="List of flagged claim spans requiring review")
    claims_evaluated: int = Field(..., ge=0, description="Total claim spans extracted and evaluated")
    issues: List[str] = Field(default_factory=list, description="Summary list of identified factual issues")
    correction_recommendations: List[str] = Field(default_factory=list, description="Actionable recommendations for revising flagged claims")
    explanation: str = Field(..., description="Comprehensive summary explanation of the verification assessment")

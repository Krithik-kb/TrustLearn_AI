"""Pydantic schemas for the Explainable Personalization Engine (PS-4)."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class RecommendationFactors(BaseModel):
    """Granular factor scores contributing to the composite personalization score."""
    topic_relevance: float = Field(..., ge=0.0, le=1.0, description="Score for topic weakness/relevance")
    difficulty_fit: float = Field(..., ge=0.0, le=1.0, description="Score for difficulty level appropriateness")
    prerequisite_relevance: float = Field(..., ge=0.0, le=1.0, description="Score for prerequisite status and ordering")
    time_fit: float = Field(..., ge=0.0, le=1.0, description="Score for fitting within student's available time")
    preference_match: float = Field(..., ge=0.0, le=1.0, description="Score for matching student's preferred learning format")
    semantic_similarity: float = Field(default=0.0, ge=0.0, le=1.0, description="TF-IDF cosine similarity score between topic/query representation and content")


class RecommendationItem(BaseModel):
    """Single personalized content recommendation item."""
    content_id: str = Field(..., description="Unique learning content identifier")
    title: str = Field(..., description="Title of the learning resource")
    topic_id: str = Field(..., description="Topic identifier associated with the content")
    topic_name: str = Field(..., description="Name of the topic")
    content_type: str = Field(..., description="Type of learning content (article, video, etc.)")
    difficulty: str = Field(..., description="Difficulty level (beginner, intermediate, advanced)")
    estimated_minutes: int = Field(..., description="Estimated completion time in minutes")
    personalization_score: float = Field(..., ge=0.0, le=1.0, description="Composite deterministic personalization score (0.0 - 1.0)")
    reason: str = Field(..., description="Human-readable explanation generated from data-driven factors")
    factors: RecommendationFactors = Field(..., description="Sub-factor breakdown scores")


class StudentProfileSummary(BaseModel):
    """Summary of student mastery state across topics."""
    primary_weaknesses: List[str] = Field(default_factory=list, description="Topics with score < 60.0%")
    developing_topics: List[str] = Field(default_factory=list, description="Topics with score 60.0% - 79.9%")
    mastered_topics: List[str] = Field(default_factory=list, description="Topics with score >= 80.0%")


class PersonalizationResponse(BaseModel):
    """Structured response object for personalized recommendations."""
    student_id: str = Field(..., description="Student identifier")
    student_name: str = Field(..., description="Student full name")
    profile_summary: StudentProfileSummary = Field(..., description="Student topic mastery breakdown")
    total_candidates_evaluated: int = Field(..., description="Total candidate resources evaluated")
    recommendations: List[RecommendationItem] = Field(..., description="Ranked list of top-k recommendations")

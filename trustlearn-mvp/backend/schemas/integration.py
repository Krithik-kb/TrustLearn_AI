"""Pydantic schemas for the PS-2 + PS-4 Integration Layer (M6)."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from backend.schemas.personalization import RecommendationFactors
from backend.schemas.trustscore import ClaimTrustResult


class IntegrationRequest(BaseModel):
    """Input payload for evaluating candidate content across both PS-4 and PS-2 engines."""
    student_id: str = Field(..., json_schema_extra={"example": "STU_001"}, description="Student identifier")
    content_id: str = Field(..., json_schema_extra={"example": "CNT_002"}, description="Learning content identifier")
    claims: List[str] = Field(default_factory=list, json_schema_extra={"example": ["A stack operates on a Last-In-First-Out (LIFO) order."]}, description="Optional factual claims associated with the content")


class PersonalizationSignalSummary(BaseModel):
    """Preserved output signals from PS-4 Personalization Engine."""
    score: float = Field(..., ge=0.0, le=1.0, description="Deterministic Personalization Score (0.0 - 1.0)")
    factors: RecommendationFactors = Field(..., description="Granular personalization factor breakdown")
    explanation: str = Field(..., description="PS-4 pedagogical suitability explanation")


class TrustSignalSummary(BaseModel):
    """Preserved output signals from PS-2 Verification & TrustScore Engine."""
    score: float = Field(..., ge=0.0, le=100.0, description="Deterministic TrustScore (0.0 - 100.0)")
    status: str = Field(..., description="Trust status category (HIGH_TRUST, MODERATE_TRUST, LOW_TRUST, VERY_LOW_TRUST, CLAIM_DATA_UNAVAILABLE)")
    evidence_coverage: float = Field(..., ge=0.0, le=1.0, description="Evidence coverage ratio")
    claims_evaluated: int = Field(..., ge=0, description="Number of claims evaluated")
    claim_results: List[ClaimTrustResult] = Field(default_factory=list, description="Per-claim verification trust results")
    explanation: str = Field(..., description="PS-2 trust summary explanation")


class IntegrationDecision(BaseModel):
    """Integration decision state and transparent rationale."""
    status: str = Field(..., description="Integration state (READY, PERSONALIZED_LOW_TRUST, TRUSTED_LOW_PERSONALIZATION, LOW_PERSONALIZATION_LOW_TRUST, CONTRADICTION_WARNING, CLAIM_DATA_UNAVAILABLE)")
    decision_basis: str = Field(..., description="Short description of the deterministic decision rule triggered")
    explanation: str = Field(..., description="Human-readable rationale explaining the combined status")


class IntegrationResult(BaseModel):
    """Complete M6 Integration output preserving independent PS-4 and PS-2 signals."""
    student_id: str = Field(..., description="Student identifier")
    content_id: str = Field(..., description="Learning content identifier")
    title: str = Field(..., description="Content title")
    topic_id: str = Field(..., description="Associated topic identifier")
    topic_name: str = Field(..., description="Associated topic name")
    content_type: Optional[str] = Field(default=None, description="Learning content format/type")
    personalization: PersonalizationSignalSummary = Field(..., description="Independently computed PS-4 signals")
    trust: TrustSignalSummary = Field(..., description="Independently computed PS-2 signals")
    integration: IntegrationDecision = Field(..., description="Transparent integration state and rationale")

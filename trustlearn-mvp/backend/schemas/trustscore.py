"""Pydantic schemas for the TrustScore Engine (PS-2 Reliability Scoring)."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from backend.schemas.verification import EvidenceItem


class ClaimTrustResult(BaseModel):
    """Detailed TrustScore calculation output for a single claim."""
    claim: str = Field(..., description="Original claim text")
    predicted_label: str = Field(..., description="Verification classification (SUPPORTED, CONTRADICTED, etc.)")
    trust_score: float = Field(..., ge=0.0, le=100.0, description="Normalized claim-level TrustScore (0.0 - 100.0)")
    evidence_support: float = Field(..., ge=0.0, le=1.0, description="Evidence support factor score")
    evidence_relevance: float = Field(..., ge=0.0, le=1.0, description="Evidence relevance factor score")
    source_authority: float = Field(..., ge=0.0, le=1.0, description="Normalized source authority score")
    verification_consistency: float = Field(..., ge=0.0, le=1.0, description="Verification consistency score")
    contradiction_penalty: float = Field(..., ge=0.0, le=100.0, description="Applied contradiction penalty points")
    explanation: str = Field(..., description="Deterministic claim-level trust explanation")
    evidence: List[EvidenceItem] = Field(
        default_factory=list,
        description="Retrieved reference evidence items evaluated for this claim"
    )


class ContentTrustRequest(BaseModel):
    """Request payload for content-level TrustScore evaluation."""
    content_id: Optional[str] = Field(None, json_schema_extra={"example": "CNT_002"}, description="Optional learning content identifier")
    claims: List[str] = Field(default_factory=list, json_schema_extra={"example": ["A stack operates on a Last-In-First-Out (LIFO) order."]}, description="List of factual claims to evaluate")
    topic_id: Optional[str] = Field(None, json_schema_extra={"example": "TOPIC_007"}, description="Optional topic identifier")


class ContentTrustResult(BaseModel):
    """Aggregated TrustScore output for a learning content resource."""
    content_id: Optional[str] = Field(None, description="Content identifier (if supplied)")
    title: Optional[str] = Field(None, description="Content title (if resolved)")
    trust_score: float = Field(..., ge=0.0, le=100.0, description="Aggregated content-level TrustScore (0.0 - 100.0)")
    trust_status: str = Field(..., description="Trust status category (HIGH_TRUST, MODERATE_TRUST, LOW_TRUST, VERY_LOW_TRUST, CLAIM_DATA_UNAVAILABLE)")
    evidence_coverage: float = Field(..., ge=0.0, le=1.0, description="Ratio of verified claims with supporting evidence")
    claims_evaluated: int = Field(..., ge=0, description="Number of claims evaluated")
    claim_results: List[ClaimTrustResult] = Field(default_factory=list, description="Detailed per-claim trust evaluation results")
    explanation: str = Field(..., description="Deterministic content-level trust summary explanation")
    limitations: List[str] = Field(default_factory=list, description="Explicit system scope limitations and heuristic disclaimers")

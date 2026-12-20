"""Pydantic schemas for the Verification Engine (PS-2)."""

from typing import List, Optional
from pydantic import BaseModel, Field


class VerificationRequest(BaseModel):
    """Input payload model for claim verification."""
    claim: str = Field(..., min_length=1, json_schema_extra={"example": "A stack follows the Last-In-First-Out principle."}, description="Target claim text to verify")
    topic_id: Optional[str] = Field(None, json_schema_extra={"example": "TOPIC_007"}, description="Optional topic identifier to narrow evidence retrieval")


class EvidenceItem(BaseModel):
    """Retrieved evidence record with relevance scoring and source provenance metadata."""
    evidence_id: str = Field(..., description="Unique evidence record identifier")
    topic_id: str = Field(..., description="Topic identifier associated with evidence")
    claim: str = Field(..., description="Core claim assertion of the evidence record")
    evidence_text: str = Field(..., description="Ground-truth reference passage")
    source_name: str = Field(..., description="Institution or publication source name")
    source_url: str = Field(..., description="Verifiable reference source URL")
    source_type: str = Field(..., description="Category of source material")
    source_authority: str = Field(..., description="Trust authority rating (high, medium, low)")
    relevance_score: float = Field(..., ge=0.0, le=1.0, description="Lexical relevance score of evidence to input claim")
    synthetic: bool = Field(default=False, description="True if evidence record is synthetic rather than externally verified")


class VerificationSignals(BaseModel):
    """Signals and numerical evidence indicators (Separate from TrustScore)."""
    evidence_relevance_score: float = Field(..., ge=0.0, le=1.0, description="Highest relevance score among retrieved evidence")
    support_score: float = Field(..., ge=0.0, le=1.0, description="Affirmative agreement score between claim and evidence")
    contradiction_score: float = Field(..., ge=0.0, le=1.0, description="Contradiction and negation score between claim and evidence")
    evidence_count: int = Field(..., ge=0, description="Total relevant evidence records evaluated")


class VerificationResponse(BaseModel):
    """Structured response output for claim verification."""
    claim: str = Field(..., description="Original input claim text")
    predicted_label: str = Field(..., description="Verification result (SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED, INSUFFICIENT_EVIDENCE)")
    evidence: List[EvidenceItem] = Field(default_factory=list, description="List of retrieved reference evidence items")
    signals: VerificationSignals = Field(..., description="Underlying evidence signals and confidence measures")
    explanation: str = Field(..., description="Deterministic, human-readable verification rationale")

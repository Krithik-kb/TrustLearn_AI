"""Verification Engine Service (PS-2 Subject-Aware & Clause-Level Relational Analysis).

Provides evidence-grounded claim verification and hallucination detection
using deterministic subject-aware BM25 + TF-IDF retrieval and clause-level
relational contradiction analysis.

ANTI-DATA-LEAKAGE GUARANTEE:
This service strictly uses datasets/evidence.csv for evidence retrieval.
It DOES NOT load, read, or reference datasets/verification_benchmark.csv or expected_label.
"""

from typing import Optional
from backend.schemas.verification import (
    VerificationResponse,
    VerificationSignals,
)
from backend.services.clause_verifier import ClauseVerifier
from backend.services.evidence_retriever import SubjectAwareEvidenceRetriever


class VerificationService:
    """Production service performing claim-evidence verification."""

    def __init__(
        self,
        retriever: Optional[SubjectAwareEvidenceRetriever] = None,
        clause_verifier: Optional[ClauseVerifier] = None,
    ) -> None:
        self._retriever = retriever
        self._clause_verifier = clause_verifier

    def _get_retriever(self) -> SubjectAwareEvidenceRetriever:
        if self._retriever is None:
            self._retriever = SubjectAwareEvidenceRetriever()
        return self._retriever

    def _get_clause_verifier(self) -> ClauseVerifier:
        if self._clause_verifier is None:
            self._clause_verifier = ClauseVerifier(retriever=self._get_retriever())
        return self._clause_verifier

    def verify_claim(self, claim: str, topic_id: Optional[str] = None) -> VerificationResponse:
        """Verifies a claim against reference evidence using clause-level relational analysis."""
        if not claim or not claim.strip():
            raise ValueError("Claim text must not be empty.")

        claim_clean = claim.strip()
        analysis = self._get_clause_verifier().analyze_claim(claim=claim_clean, topic_id=topic_id)

        evidence_items = analysis.evidence
        top_ev = evidence_items[0] if evidence_items else None

        signals = VerificationSignals(
            evidence_relevance_score=round(analysis.evidence_relevance_score, 4),
            support_score=round(analysis.support_score, 4),
            contradiction_score=round(analysis.contradiction_score, 4),
            evidence_count=len(evidence_items),
        )

        if analysis.predicted_label == "CONTRADICTED" and top_ev:
            explanation = (
                f"The claim is contradicted by evidence {top_ev.evidence_id} ({top_ev.source_name}). "
                f"{analysis.explanation}"
            )
        elif analysis.predicted_label == "PARTIALLY_SUPPORTED" and top_ev:
            explanation = (
                f"The claim is partially supported by evidence {top_ev.evidence_id} ({top_ev.source_name}). "
                f"{analysis.explanation}"
            )
        elif analysis.predicted_label == "SUPPORTED" and top_ev:
            explanation = (
                f"The claim is supported by evidence {top_ev.evidence_id} ({top_ev.source_name}). "
                f"The reference evidence confirms: '{top_ev.evidence_text}'."
            )
        elif top_ev:
            explanation = (
                f"Retrieved evidence {top_ev.evidence_id} is insufficiently grounded to establish or refute "
                f"this claim ({analysis.explanation})."
            )
        else:
            explanation = (
                f"No sufficiently relevant evidence was found in the reference corpus to establish "
                f"or contradict this claim (max evidence relevance: {signals.evidence_relevance_score:.2f})."
            )

        return VerificationResponse(
            claim=claim_clean,
            predicted_label=analysis.predicted_label,
            evidence=evidence_items,
            signals=signals,
            explanation=explanation,
        )

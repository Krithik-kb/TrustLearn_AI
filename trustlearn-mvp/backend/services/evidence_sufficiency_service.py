"""Evidence Sufficiency Measurement Service (PS-2 Gap 5).

Evaluates whether retrieved evidence is sufficient to substantiate or refute a claim,
distinguishing insufficient/ambiguous evidence from verified contradiction and capping
synthetic records below authoritative external sources.

Offline, deterministic, CPU-only.
"""

from dataclasses import dataclass
from typing import List, Set

from backend.schemas.verification import VerificationResponse
from backend.services.trustscore_service import AUTHORITY_MAP, DEFAULT_AUTHORITY


@dataclass(frozen=True)
class EvidenceSufficiencyResult:
    """Explicit evidence sufficiency assessment for a single claim."""

    sufficiency_level: str  # SUFFICIENT | PARTIAL | INSUFFICIENT
    sufficiency_score: float  # [0.0, 1.0]
    directness_score: float
    authority_score: float
    source_agreement_score: float
    completeness_score: float
    has_conflicting_sources: bool
    abstain_recommended: bool
    explanation: str


class EvidenceSufficiencyEvaluator:
    """Determines whether retrieved evidence is sufficient for a verification decision."""

    def evaluate(self, v_res: VerificationResponse) -> EvidenceSufficiencyResult:
        """Compute explicit sufficiency level, component scores, and abstention guidance."""
        evidence_items = v_res.evidence or []
        signals = v_res.signals
        label = v_res.predicted_label

        if not evidence_items:
            return EvidenceSufficiencyResult(
                sufficiency_level="INSUFFICIENT",
                sufficiency_score=0.0,
                directness_score=0.0,
                authority_score=0.0,
                source_agreement_score=0.0,
                completeness_score=0.0,
                has_conflicting_sources=False,
                abstain_recommended=True,
                explanation=(
                    "No relevant evidence records were retrieved from the corpus; "
                    "evidence is insufficient to establish or refute this claim."
                ),
            )

        relevance = max(0.0, min(1.0, float(signals.evidence_relevance_score)))

        # Directness: never treat lexical overlap alone as full support; combine support/contradiction signal with relevance
        directional_signal = max(float(signals.support_score), float(signals.contradiction_score))
        directness = round(min(1.0, 0.55 * directional_signal + 0.45 * relevance), 4)

        # Authority: cap synthetic records at 0.50 so synthetic entries are never treated as authoritative external sources
        auth_scores: List[float] = []
        distinct_sources: Set[str] = set()
        for ev in evidence_items:
            raw_auth = AUTHORITY_MAP.get((ev.source_authority or "").lower(), DEFAULT_AUTHORITY)
            if getattr(ev, "synthetic", False):
                raw_auth = min(raw_auth, 0.50)
            auth_scores.append(raw_auth)
            src_name = (ev.source_name or ev.source_url or ev.evidence_id or "").strip().lower()
            if src_name:
                distinct_sources.add(src_name)

        authority = round(0.70 * auth_scores[0] + 0.30 * (sum(auth_scores) / len(auth_scores)), 4)

        # Agreement vs disagreement between retrieved sources
        has_conflict = (signals.support_score >= 0.40 and signals.contradiction_score >= 0.40)
        if has_conflict:
            source_agreement = 0.25
        elif len(distinct_sources) >= 2:
            source_agreement = 1.0
        else:
            source_agreement = 0.70

        if label in {"SUPPORTED", "CONTRADICTED"}:
            completeness = 1.0
        elif label == "PARTIALLY_SUPPORTED":
            completeness = 0.55
        else:
            completeness = 0.20

        score = round(
            max(
                0.0,
                min(
                    1.0,
                    0.30 * relevance
                    + 0.30 * directness
                    + 0.15 * authority
                    + 0.15 * source_agreement
                    + 0.10 * completeness,
                ),
            ),
            4,
        )

        # If label is INSUFFICIENT_EVIDENCE, sufficiency cannot be SUFFICIENT
        if label == "INSUFFICIENT_EVIDENCE" or relevance < 0.25 or directness < 0.30:
            level = "INSUFFICIENT" if score < 0.45 or relevance < 0.25 else "PARTIAL"
            abstain = True
            reason = (
                f"Retrieved evidence is {level.lower()} (score={score:.2f}, relevance={relevance:.2f}, "
                f"directness={directness:.2f}); abstaining from definitive factual verdict."
            )
        elif has_conflict or label == "PARTIALLY_SUPPORTED" or score < 0.65:
            level = "PARTIAL"
            abstain = False
            reason = (
                f"Evidence provides partial sufficiency (score={score:.2f}, "
                f"{'conflicting signals detected across sources' if has_conflict else 'constraints/scope partially covered'})."
            )
        else:
            level = "SUFFICIENT"
            abstain = False
            reason = (
                f"Sufficient evidence retrieved from {len(distinct_sources)} source(s) "
                f"(score={score:.2f}, relevance={relevance:.2f}, authority={authority:.2f})."
            )

        return EvidenceSufficiencyResult(
            sufficiency_level=level,
            sufficiency_score=score,
            directness_score=directness,
            authority_score=authority,
            source_agreement_score=source_agreement,
            completeness_score=completeness,
            has_conflicting_sources=has_conflict,
            abstain_recommended=abstain,
            explanation=reason,
        )

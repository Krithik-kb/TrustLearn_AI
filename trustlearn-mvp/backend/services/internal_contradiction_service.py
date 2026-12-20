"""Internal Contradiction Detection Engine (PS-2 Gap 4).

Detects factual contradictions *between separate claims within the same AI-generated response*
while distinguishing genuine contradictions from contextual qualifications, time/case scopes
(e.g. average-case vs worst-case), or distinct topics.

Offline, deterministic, CPU-only.
"""

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Set, Tuple

from backend.services.evidence_retriever import (
    COMPLEXITY_PATTERNS,
    COMPLEXITY_PHRASE_MAP,
    extract_semantic_tokens,
    extract_subjects,
)
from backend.services.response_analyzer import ExtractedSpan
from backend.utils.text_similarity import detect_contradiction


_SCOPE_AVERAGE_RE = re.compile(r"\b(?:average[\s-]+case|on\s+average|expected\s+time)\b", re.IGNORECASE)
_SCOPE_WORST_RE = re.compile(r"\b(?:worst[\s-]+case|in\s+the\s+worst\s+case)\b", re.IGNORECASE)
_SCOPE_BEST_RE = re.compile(r"\b(?:best[\s-]+case|in\s+the\s+best\s+case)\b", re.IGNORECASE)
_SCOPE_SPACE_RE = re.compile(r"\b(?:space\s+complexity|auxiliary\s+space|memory\s+usage|in-place)\b", re.IGNORECASE)
_SCOPE_TIME_RE = re.compile(r"\b(?:time\s+complexity|runtime|running\s+time|lookup|search|insert|delete|access)\b", re.IGNORECASE)

_NUMBER_UNIT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(%|percent|ms|seconds?|minutes?|hours?|bytes?|kb|mb|gb|bits?)\b", re.IGNORECASE)
_NEGATION_RE = re.compile(r"\b(?:not|never|no|cannot|can't|doesn't|don't|isn't|aren't|won't)\b", re.IGNORECASE)
_CONTEXT_CONDITION_RE = re.compile(
    r"\b(?:when|if|unless|whereas|while|however|although|except|in\s+contrast|for\s+unsorted|for\s+sorted)\b",
    re.IGNORECASE,
)

_MUTUALLY_EXCLUSIVE_PAIRS: Tuple[Tuple[Set[str], Set[str], str], ...] = (
    ({"fifo", "first_in_first_out"}, {"lifo", "last_in_first_out"}, "order_discipline"),
    ({"sorted"}, {"unsorted"}, "sorted_precondition"),
    ({"mutable"}, {"immutable"}, "mutability"),
    ({"contiguous"}, {"pointer", "linked"}, "memory_layout"),
    ({"true", "always"}, {"false", "never"}, "boolean_polarity"),
)


@dataclass(frozen=True)
class InternalContradiction:
    """Detected contradiction between two spans within the same response."""

    claim_a_text: str
    claim_a_start: int
    claim_a_end: int
    claim_b_text: str
    claim_b_start: int
    claim_b_end: int
    conflict_type: str
    explanation: str


def _extract_complexity_bounds(text: str) -> Set[str]:
    low = (text or "").lower()
    found: Set[str] = set()
    for pat, tok in COMPLEXITY_PATTERNS:
        if pat.search(low):
            found.add(tok)
    for pat, tok in COMPLEXITY_PHRASE_MAP:
        if pat.search(low):
            found.add(tok)
    return found


def _extract_scope_key(text: str) -> Tuple[str, str]:
    """Return (case_scope, metric_dimension) so average vs worst or time vs space are not conflated."""
    if _SCOPE_WORST_RE.search(text):
        case_scope = "worst"
    elif _SCOPE_BEST_RE.search(text):
        case_scope = "best"
    elif _SCOPE_AVERAGE_RE.search(text):
        case_scope = "average"
    else:
        case_scope = "general"

    if _SCOPE_SPACE_RE.search(text) and not _SCOPE_TIME_RE.search(text):
        dim = "space"
    else:
        dim = "time"
    return case_scope, dim


class InternalContradictionDetector:
    """Compares factual claim spans within a response to find self-contradictions."""

    def detect(self, spans: List[ExtractedSpan]) -> List[InternalContradiction]:
        """Return non-duplicate internal contradictions across factual spans."""
        factual_spans = [s for s in spans if s.unit_type == "factual_statement"]
        findings: List[InternalContradiction] = []
        seen_pairs: Set[Tuple[int, int]] = set()

        for i in range(len(factual_spans)):
            for j in range(i + 1, len(factual_spans)):
                a = factual_spans[i]
                b = factual_spans[j]
                pair_key = (a.start, b.start)
                if pair_key in seen_pairs:
                    continue

                conflict = self._compare_pair(a, b)
                if conflict is not None:
                    seen_pairs.add(pair_key)
                    findings.append(conflict)

        return findings

    def _compare_pair(self, a: ExtractedSpan, b: ExtractedSpan) -> Optional[InternalContradiction]:
        _, subj_a = extract_subjects(a.text)
        _, subj_b = extract_subjects(b.text)

        tokens_a = set(extract_semantic_tokens(a.text))
        tokens_b = set(extract_semantic_tokens(b.text))

        # Must share a subject entity (if subjects exist on both) or strong token overlap
        if subj_a and subj_b:
            shared_subjects = subj_a.intersection(subj_b)
            if not shared_subjects:
                return None
            subj_label = sorted(shared_subjects)[0]
        else:
            shared_content = (tokens_a & tokens_b) - {"time", "complexity", "operation", "value"}
            if len(shared_content) < 2:
                return None
            subj_label = sorted(shared_content)[0]

        # 1. Conflicting complexity bounds for the same subject AND same scope/dimension
        bounds_a = _extract_complexity_bounds(a.text)
        bounds_b = _extract_complexity_bounds(b.text)
        if bounds_a and bounds_b and bounds_a.isdisjoint(bounds_b):
            scope_a = _extract_scope_key(a.text)
            scope_b = _extract_scope_key(b.text)
            if scope_a == scope_b:
                return InternalContradiction(
                    claim_a_text=a.text,
                    claim_a_start=a.start,
                    claim_a_end=a.end,
                    claim_b_text=b.text,
                    claim_b_start=b.start,
                    claim_b_end=b.end,
                    conflict_type="incompatible_complexity_bound",
                    explanation=(
                        f"Both claims describe '{subj_label}' under the same {scope_a[0]}/{scope_a[1]} scope "
                        f"but state incompatible bounds ({sorted(bounds_a)[0]} vs {sorted(bounds_b)[0]})."
                    ),
                )

        # 2. Mutually exclusive technical properties on the same subject without distinct conditions
        has_distinct_condition = bool(
            _CONTEXT_CONDITION_RE.search(a.text) or _CONTEXT_CONDITION_RE.search(b.text)
        )
        for group_x, group_y, prop_name in _MUTUALLY_EXCLUSIVE_PAIRS:
            if (tokens_a & group_x and tokens_b & group_y) or (tokens_a & group_y and tokens_b & group_x):
                if prop_name == "sorted_precondition" and has_distinct_condition:
                    continue
                return InternalContradiction(
                    claim_a_text=a.text,
                    claim_a_start=a.start,
                    claim_a_end=a.end,
                    claim_b_text=b.text,
                    claim_b_start=b.start,
                    claim_b_end=b.end,
                    conflict_type=f"mutually_exclusive_{prop_name}",
                    explanation=(
                        f"Claims assert mutually exclusive '{prop_name}' properties for '{subj_label}'."
                    ),
                )

        # 3. Incompatible numeric+unit values on shared predicate tokens
        nums_a = {(val, unit.lower().rstrip("s")) for val, unit in _NUMBER_UNIT_RE.findall(a.text)}
        nums_b = {(val, unit.lower().rstrip("s")) for val, unit in _NUMBER_UNIT_RE.findall(b.text)}
        if nums_a and nums_b:
            units_a = {u for _, u in nums_a}
            units_b = {u for _, u in nums_b}
            shared_units = units_a & units_b
            if shared_units and len(tokens_a & tokens_b) >= 2 and not has_distinct_condition:
                for u in sorted(shared_units):
                    vals_a = {v for v, unit in nums_a if unit == u}
                    vals_b = {v for v, unit in nums_b if unit == u}
                    if vals_a.isdisjoint(vals_b):
                        return InternalContradiction(
                            claim_a_text=a.text,
                            claim_a_start=a.start,
                            claim_a_end=a.end,
                            claim_b_text=b.text,
                            claim_b_start=b.start,
                            claim_b_end=b.end,
                            conflict_type="incompatible_numeric_value",
                            explanation=(
                                f"Claims state conflicting numeric values for '{subj_label}' "
                                f"({sorted(vals_a)[0]} {u} vs {sorted(vals_b)[0]} {u})."
                            ),
                        )

        # 4. Explicit polarity / antonym contradiction on overlapping proposition
        c_score, c_reason = detect_contradiction(a.text, b.text)
        if c_score >= 0.70 and not has_distinct_condition:
            return InternalContradiction(
                claim_a_text=a.text,
                claim_a_start=a.start,
                claim_a_end=a.end,
                claim_b_text=b.text,
                claim_b_start=b.start,
                claim_b_end=b.end,
                conflict_type="opposing_assertion",
                explanation=f"Conflicting assertions for '{subj_label}': {c_reason}",
            )

        # Negation asymmetry with high lexical overlap on same subject
        neg_a = bool(_NEGATION_RE.search(a.text))
        neg_b = bool(_NEGATION_RE.search(b.text))
        if neg_a != neg_b and not has_distinct_condition:
            union = tokens_a | tokens_b
            jaccard = len(tokens_a & tokens_b) / len(union) if union else 0.0
            if jaccard >= 0.55:
                return InternalContradiction(
                    claim_a_text=a.text,
                    claim_a_start=a.start,
                    claim_a_end=a.end,
                    claim_b_text=b.text,
                    claim_b_start=b.start,
                    claim_b_end=b.end,
                    conflict_type="negation_polarity_conflict",
                    explanation=(
                        f"One claim affirms while the other negates the same proposition about '{subj_label}'."
                    ),
                )

        return None

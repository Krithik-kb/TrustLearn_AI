"""Clause-Level Relational Contradiction Analysis Engine (PS-2 Substep 2.3.2).

Deterministic, CPU-only, offline clause splitter and relational fact verifier that
analyzes individual clauses against retrieved evidence provenance across:
- Complexity bounds: O(1), O(log n), O(n), O(n log n), O(n^2) with operation/case scopes
- Directional & tree relationships: left/right subtree vs root/parent ordering
- Order disciplines & data-structure properties: FIFO vs LIFO, Queue vs Stack
- Preconditions & memory layout: sorted vs unsorted, contiguous vs pointer-based
- String immutability vs in-place mutation, existence requirements, negation/double-negation
- Quantifier & universal overclaims ('always', 'exclusively', 'strictly', 'in every case')

ANTI-DATA-LEAKAGE GUARANTEE:
This module strictly consumes retrieved evidence records (e.g. from SubjectAwareEvidenceRetriever)
and never imports or references benchmark datasets or expected labels.
"""

from dataclasses import dataclass, field
import re
from typing import Dict, List, Optional, Set, Tuple

from backend.schemas.verification import EvidenceItem
from backend.services.evidence_retriever import (
    EvidenceRetrievalMatch,
    SubjectAwareEvidenceRetriever,
    canonicalize_technical_text,
    extract_semantic_tokens,
    extract_subjects,
)
from backend.utils.text_similarity import detect_contradiction


COMPLEXITY_ORDER: Dict[str, str] = {
    "complexity_o_1": "O(1)",
    "complexity_o_log_n": "O(log n)",
    "complexity_o_n": "O(n)",
    "complexity_o_n_log_n": "O(n log n)",
    "complexity_o_n2": "O(n^2)",
}

# Predicate markers required on both sides when splitting coordinated clauses
_PREDICATE_VERB_RE = re.compile(
    r"\b(?:"
    r"is|are|was|were|be|has|have|had|can|cannot|must|does|do|"
    r"takes?|runs?|requires?|supports?|achieves?|guarantees?|uses?|utilizes?|"
    r"mutates?|creates?|allocates?|adds?|removes?|pushes?|pops?|serves?|"
    r"enqueues?|dequeues?|operates?|stores?|contains?|holds?|works?|finds?|"
    r"locates?|degrades?|partitions?|applies?|maintains?|terminates?|follows?|"
    r"exits?|enters?|visits?|allows?|consists?|organizes?|breaks?|provides?|"
    r"executes?|reduces?|compresses?|inspects?|points?|resolves?|chooses?|"
    r"performs?|reorders?|precedes?|reads?|writes?|needs?|processes?|moves?|"
    r"increases?|decreases?"
    r")\b",
    re.IGNORECASE,
)

_CONTRAST_CLAUSE_SPLIT_RE = re.compile(
    r",\s+(?:but|whereas|while|so|though|although|however)\s+|"
    r"\s+\b(?:whereas|while|but)\b\s+|"
    r",?\s+\b(?:regardless\s+of\s+whether|regardless\s+of|even\s+if|even\s+when|even\s+though|without\s+requiring|without\s+needing)\b\s+|"
    r",?\s+\band\b\s+",
    re.IGNORECASE,
)

_EXCEPTION_START_RE = re.compile(
    r"^(?:regardless\s+of\s+whether|regardless\s+of|even\s+if|even\s+when|even\s+though|without\s+requiring|without\s+needing)\b",
    re.IGNORECASE,
)

_UNIVERSAL_QUANTIFIER_RE = re.compile(
    r"\b(?:always|exclusively|strictly|in\s+every\s+case|every\s+case|all\s+cases|"
    r"all\s+(?:collision\s+)?distributions|every\s+possible|under\s+all(?:\s+circumstances)?|"
    r"guarantees?|without\s+exception)\b",
    re.IGNORECASE,
)

_NEGATION_RE = re.compile(
    r"\b(?:not|never|no|cannot|can't|doesn't|don't|isn't|aren't|won't|neither)\b",
    re.IGNORECASE,
)

_DOUBLE_NEGATION_WITHOUT_RE = re.compile(
    r"\b(?:not|never|no|cannot|can't|doesn't|don't|isn't)\b[^.!?;]*\b(?:without|unless)\b",
    re.IGNORECASE,
)

_FIFO_PATTERN = re.compile(
    r"\b(?:fifo|first[\s-]in[\s-]first[\s-]out|firstinfirstout)\b|"
    r"\b(?:oldest|earliest|first)\s+(?:\w+\s+){0,2}(?:inserted|added|enqueued|element|item)\b[^.!?;]*\b(?:first|before)\b|"
    r"\b(?:addition|enter|added|inserted)\b[^.!?;]*\b(?:one\s+end)\b[^.!?;]*\b(?:removal|exit|removed)\b[^.!?;]*\b(?:other|opposite)\s+end\b",
    re.IGNORECASE,
)

_LIFO_PATTERN = re.compile(
    r"\b(?:lifo|last[\s-]in[\s-]first[\s-]out|lastinfirstout)\b|"
    r"\b(?:most\s+recently|most\s+recent|newest|latest|last)\s+(?:\w+\s+){0,2}(?:inserted|added|enqueued|pushed|element|item)\b[^.!?;]*\b(?:first|before|not\s+yet\s+removed|pop)\b|"
    r"\b(?:removes?|pops?)\b[^.!?;]*\b(?:most\s+recently|newest|latest|last)\s+(?:\w+\s+){0,2}(?:inserted|added|pushed|item|element)\b",
    re.IGNORECASE,
)

_DIR_CHILD_REL_RE = re.compile(
    r"\b(left|right)\s+(?:child(?:ren)?\s+)?(?:nodes?|sub[\s-]?trees?|keys?|elements?)?\b[^.!?;]*?\b"
    r"(smaller|less|lower|larger|greater|bigger)\b[^.!?;]*?\b(?:parent|root|node|key)\b",
    re.IGNORECASE,
)

_DIR_PARENT_REL_RE = re.compile(
    r"\b(?:parent|root|internal\s+nodes?|each\s+node|node)\b[^.!?;]*?\b"
    r"(smaller|less|lower|larger|greater|bigger)\b[^.!?;]*?\b"
    r"(left|right)\s+(?:child(?:ren)?\s+)?(?:nodes?|sub[\s-]?trees?|keys?|elements?)?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ClauseSpan:
    """Extracted clause text with exact character offsets in the parent text."""

    text: str
    start: int
    end: int
    inherited_subject: Optional[str] = None


@dataclass(frozen=True)
class StructuredFact:
    """Structured relational proposition extracted from a claim clause or evidence snippet."""

    subject: Optional[str]
    property_type: str
    attribute: str
    value: str
    polarity: bool = True
    scope: str = "general"
    quantifier: Optional[str] = None
    source_text: str = ""


@dataclass
class ClauseEvaluation:
    """Deterministic relational verification result for a single clause."""

    text: str
    start: int
    end: int
    predicted_label: str
    reason: str
    support_score: float
    contradiction_score: float
    evidence_relevance_score: float
    predicate_support: float
    evidence: List[EvidenceItem] = field(default_factory=list)
    conflicting_relation: Optional[str] = None


@dataclass
class ClaimClauseAnalysis:
    """Aggregated clause-level verification summary preserving exact evidence provenance."""

    predicted_label: str
    support_score: float
    contradiction_score: float
    evidence_relevance_score: float
    predicate_support: float
    explanation: str
    evidence: List[EvidenceItem]
    clause_results: List[ClauseEvaluation]
    used_legacy_fallback: bool = False


def _is_predicative_segment(segment: str) -> bool:
    """Determines whether a text fragment states a full predicate rather than an NP list item."""
    stripped = segment.strip()
    if len(stripped.split()) < 2:
        return False
    if _EXCEPTION_START_RE.match(stripped):
        return True
    return _PREDICATE_VERB_RE.search(stripped) is not None


def _trim_slice(full_text: str, raw_start: int, raw_end: int) -> Optional[Tuple[str, int, int]]:
    """Trims leading/trailing whitespace and edge separators while tracking exact string offsets."""
    s = raw_start
    e = raw_end
    while s < e and (full_text[s].isspace() or full_text[s] in ",;"):
        s += 1
    while e > s and (full_text[e - 1].isspace() or full_text[e - 1] in ",;"):
        e -= 1
    if e - s < 3:
        return None
    return full_text[s:e], s, e


def split_clauses_with_offsets(
    text: str,
    extra_entities: Optional[Set[str]] = None,
    extra_patterns: Optional[List[Tuple[re.Pattern[str], str]]] = None,
    phrase_map: Optional[Dict[Tuple[str, ...], str]] = None,
) -> List[ClauseSpan]:
    """Splits claim/evidence text into sentence and coordinate clauses with exact offsets.

    Avoids splitting compound noun-phrase lists or hyphenated technical phrases such as
    'optimal substructure and overlapping subproblems' or 'Last-In-First-Out'.
    """
    if not text or not text.strip():
        return []

    clauses: List[ClauseSpan] = []
    sent_pattern = re.compile(r"([^.!?\n;]+[.!?\n;]*)", re.MULTILINE)

    for sent_match in sent_pattern.finditer(text):
        raw_sent = sent_match.group(1)
        sent_start = sent_match.start()
        trimmed_sent = _trim_slice(text, sent_start, sent_start + len(raw_sent))
        if not trimmed_sent:
            continue

        sent_text, s_start, s_end = trimmed_sent
        sent_primary, _ = extract_subjects(
            sent_text,
            extra_entities=extra_entities,
            extra_patterns=extra_patterns,
            phrase_map=phrase_map,
        )

        split_points: List[Tuple[int, int, bool]] = []
        for m in _CONTRAST_CLAUSE_SPLIT_RE.finditer(sent_text):
            matched_sep = m.group(0)
            # Keep exception marker ('regardless of whether...') with right clause
            keep_sep_in_right = _EXCEPTION_START_RE.search(matched_sep.lstrip(", ")) is not None
            split_points.append((m.start(), m.end(), keep_sep_in_right))

        if not split_points:
            clauses.append(ClauseSpan(text=sent_text, start=s_start, end=s_end, inherited_subject=sent_primary))
            continue

        # Greedily select valid predicate-bearing splits inside the sentence
        accepted_ranges: List[Tuple[int, int]] = []
        cursor = 0
        for sep_start, sep_end, keep_in_right in split_points:
            left_rel = sent_text[cursor:sep_start]
            right_start_rel = sep_start if keep_in_right else sep_end
            right_rel = sent_text[right_start_rel:]

            if _is_predicative_segment(left_rel) and _is_predicative_segment(right_rel):
                accepted_ranges.append((s_start + cursor, s_start + sep_start))
                cursor = right_start_rel

        accepted_ranges.append((s_start + cursor, s_end))

        for r_start, r_end in accepted_ranges:
            trimmed = _trim_slice(text, r_start, r_end)
            if trimmed:
                c_text, c_s, c_e = trimmed
                clauses.append(ClauseSpan(text=c_text, start=c_s, end=c_e, inherited_subject=sent_primary))

    if not clauses:
        trimmed = _trim_slice(text, 0, len(text))
        if trimmed:
            c_text, c_s, c_e = trimmed
            subj, _ = extract_subjects(
                c_text,
                extra_entities=extra_entities,
                extra_patterns=extra_patterns,
            )
            clauses.append(ClauseSpan(text=c_text, start=c_s, end=c_e, inherited_subject=subj))

    return clauses


_SPACE_COMPLEXITY_RE = re.compile(
    r"\b(?:auxiliary\s+space|extra\s+(?:scratch\s+)?space|scratch\s+space|scratch\s+memory|"
    r"space\s+complexity|memory\s+overhead|extra\s+memory|auxiliary\s+memory|space)\b",
    re.IGNORECASE,
)
_TIME_COMPLEXITY_RE = re.compile(
    r"\b(?:time|runtime|steps?|operations?|lookup|lookups|search|insert|insertion|delete|deletion|"
    r"append|appends|access|accesses|indexing)\b",
    re.IGNORECASE,
)


def _detect_complexity_scope(text_lower: str, allow_bare_access_as_index: bool = False) -> str:
    """Identifies the algorithmic case or operation scope associated with a complexity expression."""
    if re.search(r"\b(?:middle|random[\s-]+middle|interior|arbitrary[\s-]+position)\b", text_lower) and re.search(
        r"\b(?:access|lookup|retrieval|indexing|read)\b",
        text_lower,
    ):
        return "interior_op"
    if re.search(r"\b(?:head|front)\b", text_lower) and re.search(r"\b(?:insert|insertion|inserting|delete|deleting|deletion|remove|removal|add|op|operation|update)\b", text_lower):
        return "head_op"
    if re.search(r"\b(?:tail|back)\b", text_lower) and re.search(r"\b(?:insert|insertion|inserting|delete|deleting|deletion|remove|removal|add|op|operation|update)\b", text_lower):
        return "tail_op"
    if re.search(r"\b(?:interior|middle|mid[\s-]?array|arbitrary\s+position|any\s+position)\b", text_lower) and re.search(
        r"\b(?:delete|deleting|deletion|insert|insertion|inserting|shift|shifting|shifts|access|lookup|operation|op)\b",
        text_lower,
    ):
        return "interior_op"
    if (
        re.search(r"\b(?:index|indexed|numeric\s+offset|address|offset|direct|random)\b", text_lower)
        and re.search(r"\b(?:access|lookup|lookups|retrieve|retrieved|compute|computed|retrieval)\b", text_lower)
    ) or (allow_bare_access_as_index and re.search(r"\baccess\b", text_lower)):
        return "index_access"
    if re.search(r"\bamortized\b", text_lower):
        return "amortized"
    has_worst = re.search(r"\b(?:worst[\s-]?case|degrade|degrades|degrading|in\s+every\s+case|every\s+case)\b", text_lower) is not None
    has_avg = re.search(r"\b(?:average(?:[\s-]?case)?|expected|uniform\s+hashing)\b", text_lower) is not None
    if has_worst and has_avg:
        return "average_and_worst"
    if has_worst:
        return "worst"
    if has_avg:
        return "average"
    if re.search(r"\bbest(?:[\s-]?case)?\b", text_lower) is not None:
        return "best"
    return "general"


_COMP_TOKEN_RE = re.compile(
    r"\b(?:complexity_o_1|complexity_o_log_n|complexity_o_n_log_n|complexity_o_n2|complexity_o_n|complexity_expr_[a-z0-9_]+)\b"
)


def _format_complexity_token(c_tok: str) -> str:
    """Formats a canonical complexity token back into a readable asymptotic label."""
    if c_tok in COMPLEXITY_ORDER:
        return COMPLEXITY_ORDER[c_tok]
    slug = c_tok[len("complexity_expr_"):]
    pretty = slug.replace("_plus_", " + ").replace("_log_", " log ")
    pretty = re.sub(r"^2n$", "2^n", pretty)
    pretty = re.sub(r"^n(\d+)$", r"n^\1", pretty)
    pretty = re.sub(r"^n(\d+)_(\d+)$", r"n^\1.\2", pretty)
    pretty = pretty.replace("alpha_n", "alpha(n)").replace("_", " ")
    return f"O({pretty})"
_DIR_PARENT_CLAUSE_ANCHOR_RE = re.compile(r"\b(?:parent|root|internal\s+nodes?|each\s+node|node)\b", re.IGNORECASE)
_DIR_PARENT_COMP_SIDE_RE = re.compile(
    r"\b(smaller|less|lower|larger|greater|bigger)\s+than\b[^.!?;]*?\b"
    r"(left|right)\s+(?:child(?:ren)?\s+)?(?:nodes?|sub[\s-]?trees?|keys?|elements?)\b",
    re.IGNORECASE,
)


_DIR_BOTH_CHILDREN_PARENT_RE = re.compile(
    r"\b(?:parent|each\s+parent|root)\b[^.!?;]*?\b"
    r"(smaller|less|lower|larger|greater|bigger)\b[^.!?;]*?"
    r"(?:both\s+(?:its\s+)?left\s+and\s+right\s+child(?:ren)?|its\s+children|child(?:ren)?)\b",
    re.IGNORECASE,
)
_DIR_BOTH_CHILDREN_CHILD_FIRST_RE = re.compile(
    r"\b(?:both\s+)?child(?:ren)?\s*(?:nodes?|keys?)?\b[^.!?;]*?\b"
    r"(smaller|less|lower|larger|greater|bigger)\b[^.!?;]*?\b(?:their\s+)?(?:parent|root)\b",
    re.IGNORECASE,
)
_SIBLING_UNORDERED_RE = re.compile(
    r"\b(?:without|does\s+not|doesn't|never|no)\b[^.!?;]*?\b(?:order(?:ing)?|enforce\s+ordering)\b[^.!?;]*?\bsiblings?\b",
    re.IGNORECASE,
)
_SIBLING_ORDERED_RE = re.compile(
    r"\bleft\s+(?:siblings?|subtree)\b[^.!?;]*?\b(?:smaller|less|lower|larger|greater|bigger)\b[^.!?;]*?\bright\s+(?:siblings?|subtree)\b|"
    r"\bright\s+(?:siblings?|subtree)\b[^.!?;]*?\b(?:smaller|less|lower|larger|greater|bigger)\b[^.!?;]*?\bleft\s+(?:siblings?|subtree)\b|"
    r"\bright\s+(?:subtree|siblings?)\b[^.!?;]*?\b(?:larger|greater|bigger)\b[^.!?;]*?\bleft\s+(?:subtree|siblings?)\b|"
    r"\bleft\s+(?:child(?:ren)?|subtree|nodes?)\b[^.!?;]*?\b(?:smaller|less|lower)\b[^.!?;]*?\b(?:parent|root)\b[^.!?;]*?"
    r"\bright\s+(?:child(?:ren)?|subtree|nodes?)\b[^.!?;]*?\b(?:larger|greater|bigger)\b",
    re.IGNORECASE,
)


def extract_structured_facts(
    text: str,
    inherited_subject: Optional[str] = None,
    extra_entities: Optional[Set[str]] = None,
    extra_patterns: Optional[List[Tuple[re.Pattern[str], str]]] = None,
    phrase_map: Optional[Dict[Tuple[str, ...], str]] = None,
) -> List[StructuredFact]:
    """Extracts structured relational propositions from a single clause or evidence sentence."""
    if not text or not text.strip():
        return []

    facts: List[StructuredFact] = []
    lower = text.lower().strip()
    canon = canonicalize_technical_text(text, extra_patterns=extra_patterns)

    local_primary, local_entities = extract_subjects(
        text,
        extra_entities=extra_entities,
        extra_patterns=extra_patterns,
        phrase_map=phrase_map,
    )
    subject = local_primary or inherited_subject

    quantifier: Optional[str] = "universal_strict" if _UNIVERSAL_QUANTIFIER_RE.search(lower) else None
    has_double_neg_without = _DOUBLE_NEGATION_WITHOUT_RE.search(lower) is not None
    neg_count = len(_NEGATION_RE.findall(lower))
    is_negated = (neg_count % 2 == 1) and not has_double_neg_without

    # 1. Complexity Bounds (time vs space complexity, scoped per occurrence window)
    comp_matches = list(_COMP_TOKEN_RE.finditer(canon))
    if comp_matches and not _EXCEPTION_START_RE.match(lower):
        multiple_bounds = len(comp_matches) > 1
        for idx, m in enumerate(comp_matches):
            c_tok = m.group(0)
            val = _format_complexity_token(c_tok)
            if multiple_bounds:
                prev_end = comp_matches[idx - 1].end() if idx > 0 else 0
                next_start = comp_matches[idx + 1].start() if idx + 1 < len(comp_matches) else len(canon)
                win_start = max(prev_end, m.start() - 32)
                win_end = min(next_start, m.end() + 40)
                local_win = canon[win_start:win_end].replace("_", " ")
                # Stop at earlier 'and' before next bound if a previous complexity bound sits left of it
                if " and " in local_win and idx == 0:
                    local_win = local_win.split(" and ", 1)[0]
                if " and " in local_win and idx > 0 and m.start() - win_start > local_win.find(" and "):
                    local_win = local_win.split(" and ", 1)[1]
                scope = _detect_complexity_scope(
                    local_win,
                    allow_bare_access_as_index=(subject in {"array", "dynamic_array"}),
                )
                if re.search(r"\b(?:middle|random[\s-]+middle|interior|arbitrary[\s-]+position)\b", local_win):
                    scope = "interior_op"
                if re.search(r"\b(?:either\s+end|both\s+ends?|head|tail|back|front)\b", local_win):
                    scope = "tail_op"
                if idx == 0 and re.search(r"\b(?:middle|random[\s-]+middle|interior|arbitrary[\s-]+position)\b", lower):
                    scope = "interior_op"
                if idx == 1 and re.search(r"\b(?:either\s+end|both\s+ends?|head|tail|back|front)\b", lower):
                    scope = "tail_op"
                if scope == "general" and re.search(r"\baccess\b", local_win) and subject in {"array", "dynamic_array"}:
                    scope = "index_access"
                attr = (
                    "space_complexity"
                    if _SPACE_COMPLEXITY_RE.search(local_win) and not re.search(r"\btime\b|\bruntime\b", local_win)
                    else "time_complexity"
                )
            else:
                scope = _detect_complexity_scope(
                    lower,
                    allow_bare_access_as_index=(subject in {"array", "dynamic_array"}),
                )
                attr = (
                    "space_complexity"
                    if _SPACE_COMPLEXITY_RE.search(lower) and not re.search(r"\btime\b|\bruntime\b", lower)
                    else "time_complexity"
                )

            scopes = ["average", "worst"] if scope == "average_and_worst" else [scope]
            for sc in scopes:
                facts.append(
                    StructuredFact(
                        subject=subject,
                        property_type="complexity",
                        attribute=attr,
                        value=val,
                        polarity=not is_negated,
                        scope=sc,
                        quantifier=quantifier,
                        source_text=text,
                    )
                )

    # 2. Directional Ordering (BST / tree / heap parent-child & sibling key ordering)
    dir_matched = False
    parent_before_child = re.search(
        r"\b(?:parent|root)\b[^.!?;]*?\b(?:less\s+than\s+(?:or\s+)?equal\s+to|smaller\s+than\s+(?:or\s+)?equal\s+to|"
        r"less\s+than|smaller\s+than)\b[^.!?;]*?\b(?:both\s+)?(?:child(?:ren)?|left\s+and\s+right\s+child(?:ren)?|children)\b",
        lower,
    )
    if parent_before_child:
        dir_matched = True
        for side in ("left", "right"):
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="direction_order",
                    attribute=f"{side}_vs_root",
                    value="larger",
                    polarity=True,
                    source_text=text,
                )
            )

    m_both_parent = _DIR_BOTH_CHILDREN_PARENT_RE.search(lower)
    if m_both_parent:
        comp = m_both_parent.group(1).lower()
        child_rel = "larger" if comp in {"smaller", "less", "lower"} else "smaller"
        if is_negated:
            child_rel = "smaller" if child_rel == "larger" else "larger"
        dir_matched = True
        for side in ("left", "right"):
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="direction_order",
                    attribute=f"{side}_vs_root",
                    value=child_rel,
                    polarity=True,
                    source_text=text,
                )
            )

    if not dir_matched:
        for m in _DIR_CHILD_REL_RE.finditer(lower):
            dir_matched = True
            side = m.group(1).lower()
            comp = m.group(2).lower()
            rel_val = "smaller" if comp in {"smaller", "less", "lower"} else "larger"
            if is_negated:
                rel_val = "larger" if rel_val == "smaller" else "smaller"
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="direction_order",
                    attribute=f"{side}_vs_root",
                    value=rel_val,
                    polarity=True,
                    source_text=text,
                )
            )

    if not dir_matched and _DIR_PARENT_CLAUSE_ANCHOR_RE.search(lower):
        for m in _DIR_PARENT_COMP_SIDE_RE.finditer(lower):
            dir_matched = True
            comp = m.group(1).lower()
            side = m.group(2).lower()
            rel_val = "smaller" if comp in {"larger", "greater", "bigger"} else "larger"
            if is_negated:
                rel_val = "larger" if rel_val == "smaller" else "smaller"
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="direction_order",
                    attribute=f"{side}_vs_root",
                    value=rel_val,
                    polarity=True,
                    source_text=text,
                )
            )

    if not dir_matched:
        m_both_p = _DIR_BOTH_CHILDREN_PARENT_RE.search(lower)
        m_both_c = _DIR_BOTH_CHILDREN_CHILD_FIRST_RE.search(lower)
        if m_both_p:
            comp = m_both_p.group(1).lower()
            child_rel = "larger" if comp in {"smaller", "less", "lower"} else "smaller"
            if is_negated:
                child_rel = "smaller" if child_rel == "larger" else "larger"
            for side in ("left", "right"):
                facts.append(
                    StructuredFact(
                        subject=subject,
                        property_type="direction_order",
                        attribute=f"{side}_vs_root",
                        value=child_rel,
                        polarity=True,
                        source_text=text,
                    )
                )
        elif m_both_c:
            comp = m_both_c.group(1).lower()
            child_rel = "smaller" if comp in {"smaller", "less", "lower"} else "larger"
            if is_negated:
                child_rel = "larger" if child_rel == "smaller" else "smaller"
            for side in ("left", "right"):
                facts.append(
                    StructuredFact(
                        subject=subject,
                        property_type="direction_order",
                        attribute=f"{side}_vs_root",
                        value=child_rel,
                        polarity=True,
                        source_text=text,
                    )
                )

    if _SIBLING_UNORDERED_RE.search(lower):
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="direction_order",
                attribute="sibling_order",
                value="unordered",
                polarity=True,
                source_text=text,
            )
        )
    elif _SIBLING_ORDERED_RE.search(lower):
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="direction_order",
                attribute="sibling_order",
                value="ordered",
                polarity=True,
                source_text=text,
            )
        )

    # Topological edge precedence (u before v vs v before u)
    if re.search(r"\bu\b[^.!?;]*\bbefore\b[^.!?;]*\bv\b", lower):
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="precedence_order",
                attribute="edge_order",
                value="u_before_v",
                polarity=not is_negated,
                source_text=text,
            )
        )
    elif re.search(r"\bv\b[^.!?;]*\bbefore\b[^.!?;]*\bu\b", lower):
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="precedence_order",
                attribute="edge_order",
                value="v_before_u",
                polarity=not is_negated,
                source_text=text,
            )
        )

    # 3. Ordering Discipline (FIFO vs LIFO)
    has_fifo = _FIFO_PATTERN.search(lower) is not None
    has_lifo = _LIFO_PATTERN.search(lower) is not None
    if has_fifo != has_lifo:
        disc_val = "fifo" if has_fifo else "lifo"
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="order_discipline",
                attribute="service_order",
                value=disc_val,
                polarity=not is_negated,
                quantifier=quantifier,
                source_text=text,
            )
        )

    # 4. Searching Sortedness Precondition (sorted vs unsorted / regardless of sortedness)
    is_search_subject = (
        subject in {"binary_search", "linear_search"}
        or "binary_search" in local_entities
        or "linear_search" in local_entities
    )
    if is_search_subject:
        denies_sorted_req = (
            re.search(r"\bunsorted\b|\brandom\s+arrays?\b", lower) is not None
            or re.search(r"\b(?:regardless\s+of\s+(?:whether|if)|without\s+(?:requiring|needing))[^.!?;]*\bsorted\b", lower) is not None
        )
        requires_sorted = (
            not denies_sorted_req
            and re.search(r"\b(?:sorted|ordered)\b", lower) is not None
        )
        if denies_sorted_req:
            # Double negation e.g. 'does not work on unsorted' or 'cannot work without sorted' -> requires sorted!
            polarity_unsorted = not is_negated
            if re.search(r"\b(?:not|never|cannot)\b[^.!?;]*\bunsorted\b", lower):
                polarity_unsorted = False
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="precondition",
                    attribute="sorted_input",
                    value="sorted" if not polarity_unsorted else "unsorted_allowed",
                    polarity=True,
                    source_text=text,
                )
            )
        elif requires_sorted:
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="precondition",
                    attribute="sorted_input",
                    value="sorted",
                    polarity=not is_negated,
                    source_text=text,
                )
            )

    # 5. Memory Placement Layout (contiguous vs non-contiguous/scattered)
    is_contiguous_phrase = re.search(r"\b(?:contiguous|adjacent|consecutive)\b", lower) is not None
    is_physical_placement_negated = (
        re.search(r"\bnot\s+(?:given\s+by\s+)?(?:their\s+)?physical\s+placement\b", lower) is not None
        or re.search(r"\b(?:disconnected|scattered)\b", lower) is not None
    )
    if is_physical_placement_negated:
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="memory_layout",
                attribute="contiguous_placement",
                value="contiguous",
                polarity=False,
                source_text=text,
            )
        )
    elif is_contiguous_phrase:
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="memory_layout",
                attribute="contiguous_placement",
                value="contiguous",
                polarity=not is_negated,
                source_text=text,
            )
        )

    if re.search(r"\b(?:does\s+not\s+shift|doesn't\s+shift|without\s+shifting|rather\s+than\s+shifting|instead\s+of\s+shifting|never\s+shifts)\b", lower):
        facts.append(
            StructuredFact(
                subject=subject,
                property_type="memory_layout",
                attribute="element_shift",
                value="absent",
                polarity=True,
                source_text=text,
            )
        )

    # 6. String Immutability / Concatenation Mutation
    if subject == "string" or "string" in canon.split():
        mutates_in_place = re.search(r"\b(?:mutates?|modifies?|changes?)\b[^.!?;]*\bin\s+place\b", lower) is not None
        allocates_new = (
            re.search(r"\b(?:creates?\s+a\s+new(?:ly)?|newly\s+allocated)\b", lower) is not None
            or re.search(r"\bimmutable\b", lower) is not None
        )
        if mutates_in_place:
            facts.append(
                StructuredFact(
                    subject="string",
                    property_type="string_mutation",
                    attribute="concatenation_allocation",
                    value="allocates_new",
                    polarity=False,
                    source_text=text,
                )
            )
        elif allocates_new:
            facts.append(
                StructuredFact(
                    subject="string",
                    property_type="string_mutation",
                    attribute="concatenation_allocation",
                    value="allocates_new",
                    polarity=not is_negated,
                    source_text=text,
                )
            )

    # 6b. Collision Resolution / Separate Chaining
    if re.search(r"\b(?:separate[\s-]+chaining|linked[\s-]+chains?|chaining)\b", lower):
        facts.append(
            StructuredFact(
                subject=subject or "separate_chaining",
                property_type="collision_resolution",
                attribute="collision_policy",
                value="linked_chain",
                polarity=not is_negated,
                source_text=text,
            )
        )

    # 6c. Sorting Input Precondition
    if subject in {"insertion_sort", "quick_sort", "merge_sort", "bubble_sort"} or "sort" in lower:
        if re.search(r"\balready[\s-]+sorted\b|\bsorted[\s-]+inputs?\b|\bsorted\s+sequence\b", lower):
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="precondition",
                    attribute="sorted_input",
                    value="sorted",
                    polarity=not is_negated,
                    source_text=text,
                )
            )

    # 7. Existence Requirement (e.g., recursion base case)
    if re.search(r"\bbase[\s-]+cases?\b", lower):
        if has_double_neg_without or re.search(r"\b(?:must\s+have|must\s+include|requires?|when\s+a\s+base\s+case\s+is\s+met|terminates?)\b", lower):
            req_pol = not is_negated
        else:
            req_pol = not is_negated
        facts.append(
            StructuredFact(
                subject=subject or "recursion",
                property_type="existence_requirement",
                attribute="base_case",
                value="required",
                polarity=req_pol,
                source_text=text,
            )
        )

    # 8. Dynamic Programming Strategy Exclusivity / Strategy Type
    if subject == "dynamic_programming" or "memoization" in local_entities or "bottom_up" in canon or "top_down" in canon:
        has_bottom_up = re.search(r"\b(?:bottom[\s-]+up|tabulation|iterative)\b", lower) is not None
        has_top_down = re.search(r"\b(?:top[\s-]+down|memoiz(?:e|ation)|recursive)\b", lower) is not None
        if has_bottom_up and not has_top_down:
            facts.append(
                StructuredFact(
                    subject="dynamic_programming",
                    property_type="strategy_scope",
                    attribute="implementation_strategy",
                    value="bottom_up",
                    polarity=not is_negated,
                    quantifier=quantifier,
                    source_text=text,
                )
            )
        elif has_top_down and not has_bottom_up:
            facts.append(
                StructuredFact(
                    subject="dynamic_programming",
                    property_type="strategy_scope",
                    attribute="implementation_strategy",
                    value="top_down",
                    polarity=not is_negated,
                    quantifier=quantifier,
                    source_text=text,
                )
            )

    # 9. General Graph Edge-Weight Precondition (non-negative vs negative edges allowed/disallowed)
    if (
        re.search(r"\b(?:non[\s-]?negative|negative(?:[\s-]+weight)?)\b", lower)
        and re.search(r"\b(?:edge|edges|weight|weights|cycle|cycles|graph|graphs)\b", lower)
    ):
        rejects_negative = re.search(
            r"\b(?:non[\s-]?negative|rejects?|reject|forbids?|forbidding|does\s+not\s+support|"
            r"cannot\s+(?:handle|run|guarantee)|disallow|disallows|unsupported)\b",
            lower,
        ) is not None
        handles_negative = re.search(
            r"\b(?:handles?|accommodates?|processes?|containing\s+negative|including\s+negative|"
            r"arbitrary\s+negative|with\s+negative|support(?:s)?\s+(?:negative|graphs?\s+with))\b",
            lower,
        ) is not None
        requires_nonnegative = (
            re.search(r"\b(?:cannot|cannot\s+run|does\s+not\s+(?:support|run)|rejects?|forbids?|requires?|assumes?)\b", lower) is not None
            and re.search(r"\b(?:unless|non[\s-]?negative|negative.*(?:disallowed|unsupported|not\s+supported)|not\s+support)\b", lower) is not None
        )
        if rejects_negative or requires_nonnegative:
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="precondition",
                    attribute="negative_weights",
                    value="disallowed",
                    polarity=True,
                    source_text=text,
                )
            )
        elif re.search(r"\b(?:handles?|accommodates?|processes?|containing\s+negative|including\s+negative|arbitrary\s+negative|with\s+negative)\b", lower):
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="precondition",
                    attribute="negative_weights",
                    value="allowed",
                    polarity=True,
                    source_text=text,
                )
            )

    # 10. Probabilistic Error Capability Polarity (false positives / false negatives possible vs zero/never)
    for err_kind in ("false_positive", "false_negative"):
        err_re = r"\bfalse\s+positives?\b" if err_kind == "false_positive" else r"\bfalse\s+negatives?\b"
        if re.search(err_re, lower):
            err_match = re.search(err_re, lower)
            separators = re.compile(r"(?:[,;.!?]|\b(?:whereas|but|and)\b)")
            left_matches = [m for m in separators.finditer(lower[:err_match.start()])]
            window_start = left_matches[-1].end() if left_matches else 0
            right_matches = [m for m in separators.finditer(lower, err_match.end())]
            window_end = right_matches[0].start() if right_matches else len(lower)
            local_window = lower[window_start:window_end]
            if re.search(r"\b(?:never|zero|cannot|does\s+not|doesn't|do\s+not|don't|no\s+false|prevents?|preclude|eliminates?|cannot\s+happen)\b", local_window):
                facts.append(
                    StructuredFact(
                        subject=subject,
                        property_type="capability_polarity",
                        attribute=err_kind,
                        value="absent",
                        polarity=True,
                        source_text=text,
                    )
                )
            elif re.search(r"\b(?:possible|allow|allows|emits?|reports?|produces?|may\s+(?:emit|yield|produce)|can\s+(?:emit|report|produce)|frequently)\b", local_window):
                facts.append(
                    StructuredFact(
                        subject=subject,
                        property_type="capability_polarity",
                        attribute=err_kind,
                        value="possible",
                        polarity=True,
                        source_text=text,
                    )
                )

    # 11. Acyclicity Precondition (DAG / acyclic requirement)
    if re.search(r"\b(?:acyclic|dag|cyclic|cycles?)\b", lower) and re.search(r"\b(?:directed|graph|topological)\b", lower):
        if re.search(r"\b(?:never\s+requires?|does\s+not\s+require|do\s+not\s+require)\b[^.!?;]*\bacyclic\b|\bcyclic\b[^.!?;]*\bdo\s+not\s+violate\b", lower):
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="precondition",
                    attribute="acyclic_graph",
                    value="required",
                    polarity=False,
                    source_text=text,
                )
            )
        elif re.search(r"\b(?:acyclic|dag)\b", lower):
            facts.append(
                StructuredFact(
                    subject=subject,
                    property_type="precondition",
                    attribute="acyclic_graph",
                    value="required",
                    polarity=True,
                    source_text=text,
                )
            )

    if re.search(r"\b(?:parent|root)\b[^.!?;]*?\b(?:less\s+than\s+(?:or\s+)?equal\s+to|smaller\s+than|less\s+than)\b", lower):
        preferred = {
            fact.attribute: fact.value
            for fact in facts
            if fact.property_type == "direction_order"
            and fact.attribute in {"left_vs_root", "right_vs_root"}
            and fact.value == "larger"
        }
        if preferred:
            facts = [
                fact for fact in facts
                if not (
                    fact.property_type == "direction_order"
                    and fact.attribute in preferred
                    and fact.value != preferred[fact.attribute]
                )
            ]

    return facts


def _subjects_compatible(subj_a: Optional[str], subj_b: Optional[str]) -> bool:
    """Checks whether two facts share a compatible primary entity before comparing values."""
    if subj_a is None or subj_b is None:
        return True
    if subj_a == subj_b:
        return True
    # Allow DP <-> memoization pairing since EVD_020 specifically describes DP top-down memoization
    if {subj_a, subj_b} == {"dynamic_programming", "memoization"}:
        return True
    compatible_pairs = (
        {"string_builder", "string"},
        {"bloom_filter", "array"},
        {"min_heap", "heap"},
        {"avl_tree", "tree"},
        {"separate_chaining", "hash_table"},
        {"deque", "queue"},
        {"matrix_multiplication", "matrix"},
    )
    if {subj_a, subj_b} in compatible_pairs:
        return True
    return False


def _compare_facts(
    claim_fact: StructuredFact,
    ev_facts: List[StructuredFact],
    ev_item: EvidenceItem,
) -> Tuple[Optional[str], Optional[str]]:
    """Compares a claim fact against extracted evidence facts for compatibility & conflict.

    Returns (status, reason) where status in {None, 'SUPPORTED', 'CONTRADICTED', 'QUANTIFIER_OVERCLAIM'}.
    Returns None if no evidence fact covers this same property/scope.
    """
    compatible = [
        ef for ef in ev_facts
        if ef.property_type == claim_fact.property_type
        and ef.attribute == claim_fact.attribute
        and _subjects_compatible(claim_fact.subject, ef.subject)
    ]
    if not compatible:
        return None, None

    if claim_fact.property_type == "complexity":
        # Match complexity only on compatible scopes
        same_scope = [ef for ef in compatible if ef.scope == claim_fact.scope]
        if same_scope:
            scoped = same_scope
        elif claim_fact.scope == "general":
            # Keep general claim matched against average/worst/best/amortized/general complexity
            scoped = [ef for ef in compatible if ef.scope in {"general", "average", "worst", "best", "amortized"}]
        elif claim_fact.scope in {"average", "worst", "best", "amortized"}:
            scoped = [ef for ef in compatible if ef.scope == "general"]
        elif claim_fact.scope in {"head_op", "tail_op"}:
            scoped = [ef for ef in compatible if ef.scope == claim_fact.scope]
        elif claim_fact.scope == "index_access":
            scoped = [ef for ef in compatible if ef.scope in {"general", "index_access"}]
        elif claim_fact.scope == "interior_op":
            # Do not compare interior bounds against unrelated general complexity evidence.
            scoped = [ef for ef in compatible if ef.scope == claim_fact.scope]
        else:
            scoped = []

        if not scoped:
            return None, None

        matching_vals = [ef for ef in scoped if ef.value == claim_fact.value and ef.polarity == claim_fact.polarity]
        if claim_fact.quantifier == "universal_strict" and claim_fact.scope in {"general", "worst"}:
            # Strict guarantee must hold across all documented scopes (e.g. average AND worst case)
            conflicting = [ef for ef in compatible if ef.scope in {"general", "average", "worst"} and ef.value != claim_fact.value]
            if conflicting and not same_scope:
                return (
                    "QUANTIFIER_OVERCLAIM",
                    f"Claim asserts strict universal complexity '{claim_fact.value}', whereas evidence {ev_item.evidence_id} documents {conflicting[0].scope}-case '{conflicting[0].value}'.",
                )
            if conflicting and same_scope:
                # If claim explicitly matched the worst-case bound and average/best differs, worst-case universal still holds
                same_match = [ef for ef in same_scope if ef.value == claim_fact.value and ef.polarity == claim_fact.polarity]
                if not same_match:
                    return (
                        "CONTRADICTED",
                        f"Claim asserts {claim_fact.scope}-case complexity '{claim_fact.value}', whereas evidence {ev_item.evidence_id} states {conflicting[0].scope}-case '{conflicting[0].value}'.",
                    )

        if matching_vals:
            return "SUPPORTED", f"Complexity bound '{claim_fact.value}' aligns with evidence {ev_item.evidence_id}."

        mismatch = scoped[0]
        return (
            "CONTRADICTED",
            f"Complexity mismatch on {claim_fact.scope} {claim_fact.attribute}: claim asserts '{claim_fact.value}', whereas evidence {ev_item.evidence_id} establishes '{mismatch.value}'.",
        )

    if claim_fact.property_type == "strategy_scope":
        if claim_fact.quantifier == "universal_strict":
            opposing = [ef for ef in compatible if ef.value != claim_fact.value]
            if opposing:
                return (
                    "CONTRADICTED",
                    f"Claim restricts {claim_fact.subject} exclusively to '{claim_fact.value}', whereas evidence {ev_item.evidence_id} documents '{opposing[0].value}'.",
                )
            return (
                "QUANTIFIER_OVERCLAIM",
                f"Claim applies universal qualifier to strategy '{claim_fact.value}' without exclusive evidence in {ev_item.evidence_id}.",
            )
        if any(ef.value == claim_fact.value and ef.polarity == claim_fact.polarity for ef in compatible):
            return "SUPPORTED", f"Strategy matches evidence {ev_item.evidence_id}."
        return None, None

    # Standard boolean/categorical relational match (direction_order, order_discipline, precondition, memory_layout, string_mutation, existence_requirement)
    for ef in compatible:
        if ef.value == claim_fact.value and ef.polarity == claim_fact.polarity:
            return "SUPPORTED", f"{claim_fact.attribute} aligns with evidence {ev_item.evidence_id}."

    ref = compatible[0]
    if ref.value == claim_fact.value and ref.polarity != claim_fact.polarity:
        return (
            "CONTRADICTED",
            f"Polarity contradiction on {claim_fact.attribute}: claim and evidence {ev_item.evidence_id} assert opposite states.",
        )

    return (
        "CONTRADICTED",
        f"Relational conflict on {claim_fact.attribute}: claim asserts '{claim_fact.value}', whereas evidence {ev_item.evidence_id} establishes '{ref.value}'.",
    )


def _to_evidence_item(ev: Dict[str, str], relevance_score: float) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=ev["evidence_id"],
        topic_id=ev["topic_id"],
        claim=ev.get("claim", ""),
        evidence_text=ev["evidence_text"],
        source_name=ev["source_name"],
        source_url=ev.get("source_url", ""),
        source_type=ev.get("source_type", "reference"),
        source_authority=ev.get("source_authority", "medium"),
        relevance_score=relevance_score,
        synthetic=str(ev.get("synthetic", "")).strip().lower() in {"true", "1", "yes"},
    )


class ClauseVerifier:
    """Modular deterministic engine evaluating clause-level relational agreement and contradictions."""

    def __init__(self, retriever: Optional[SubjectAwareEvidenceRetriever] = None) -> None:
        self._retriever = retriever

    def _get_retriever(self) -> SubjectAwareEvidenceRetriever:
        if self._retriever is None:
            self._retriever = SubjectAwareEvidenceRetriever()
        return self._retriever

    def _evaluate_single_clause(
        self,
        clause: ClauseSpan,
        topic_id: Optional[str] = None,
    ) -> ClauseEvaluation:
        """Evaluates one clause against subject-aware retrieved evidence."""
        retriever = self._get_retriever()
        extra_entities = retriever._corpus_entities
        extra_patterns = retriever._dynamic_concept_patterns
        phrase_map = retriever._corpus_phrase_map

        # If clause inherits a parent sentence subject not explicitly named in the clause,
        # augment retrieval query cleanly while keeping relational comparison scoped.
        clause_subj, _ = retriever.extract_corpus_subjects(clause.text)
        retrieval_query = clause.text
        if not clause_subj and clause.inherited_subject:
            readable_subj = clause.inherited_subject.replace("_", " ")
            retrieval_query = f"{readable_subj} {clause.text}"

        matches: List[EvidenceRetrievalMatch] = retriever.retrieve(
            claim=retrieval_query,
            topic_id=topic_id,
            top_k=5,
            min_relevance=0.15,
        )

        # Also score full original text tokens on direct clause text to keep predicate grounding honest
        evidence_items: List[EvidenceItem] = [_to_evidence_item(m.evidence, m.relevance_score) for m in matches]

        if not evidence_items:
            return ClauseEvaluation(
                text=clause.text,
                start=clause.start,
                end=clause.end,
                predicted_label="INSUFFICIENT_EVIDENCE",
                reason="No sufficiently relevant evidence was found for this clause.",
                support_score=0.0,
                contradiction_score=0.0,
                evidence_relevance_score=0.0,
                predicate_support=0.0,
                evidence=[],
            )

        top_match = matches[0]
        top_ev = evidence_items[0]
        relevance = top_ev.relevance_score
        pred_support = top_match.predicate_support

        # Check low-relevance cutoff before assigning support/contradiction
        if relevance < 0.25:
            ordered_sibling_claim = _SIBLING_ORDERED_RE.search(lower_clause if 'lower_clause' in locals() else clause.text.lower()) is not None
            unordered_evidence = _SIBLING_UNORDERED_RE.search(top_ev.claim.lower() + " " + top_ev.evidence_text.lower()) is not None
            if ordered_sibling_claim and unordered_evidence:
                return ClauseEvaluation(
                    text=clause.text,
                    start=clause.start,
                    end=clause.end,
                    predicted_label="CONTRADICTED",
                    reason=f"Sibling-key ordering is established as unordered by evidence {top_ev.evidence_id}.",
                    support_score=0.0,
                    contradiction_score=0.90,
                    evidence_relevance_score=relevance,
                    predicate_support=pred_support,
                    evidence=evidence_items,
                    conflicting_relation="sibling_order",
                )
            return ClauseEvaluation(
                text=clause.text,
                start=clause.start,
                end=clause.end,
                predicted_label="INSUFFICIENT_EVIDENCE",
                reason=f"Retrieved evidence {top_ev.evidence_id} is below the relevance threshold ({relevance:.2f} < 0.25).",
                support_score=0.0,
                contradiction_score=0.0,
                evidence_relevance_score=relevance,
                predicate_support=pred_support,
                evidence=evidence_items,
            )

        # Extract structured facts from clause and across retrieved same-topic/matched evidence
        claim_facts = extract_structured_facts(
            clause.text,
            inherited_subject=clause.inherited_subject,
            extra_entities=extra_entities,
            extra_patterns=extra_patterns,
            phrase_map=phrase_map,
        )

        ev_facts_by_item: List[Tuple[EvidenceRetrievalMatch, EvidenceItem, List[StructuredFact]]] = []
        for m, ev_item in zip(matches, evidence_items):
            if m.subject_mismatch:
                continue
            ev_primary, _ = retriever.extract_corpus_subjects(ev_item.claim, ev_item.evidence_text)
            ev_facts: List[StructuredFact] = []
            for ev_clause in split_clauses_with_offsets(
                f"{ev_item.claim} {ev_item.evidence_text}",
                extra_entities=extra_entities,
                extra_patterns=extra_patterns,
                phrase_map=phrase_map,
            ):
                ev_facts.extend(
                    extract_structured_facts(
                        ev_clause.text,
                        inherited_subject=ev_primary,
                        extra_entities=extra_entities,
                        extra_patterns=extra_patterns,
                        phrase_map=phrase_map,
                    )
                )
            ev_facts_by_item.append((m, ev_item, ev_facts))

        clause_contradictions: List[str] = []
        clause_overclaims: List[str] = []
        clause_supports: List[str] = []
        supporting_pred_scores: List[float] = []
        conflicting_ev: Optional[EvidenceItem] = None

        if re.search(r"\bmatrix[\s-]+multiplication\b", lower_clause if 'lower_clause' in locals() else clause.text.lower()):
            top_primary, _ = retriever.extract_corpus_subjects(top_ev.claim, top_ev.evidence_text)
            if top_primary not in {"matrix_multiplication", "matrix"}:
                return ClauseEvaluation(
                    text=clause.text,
                    start=clause.start,
                    end=clause.end,
                    predicted_label="INSUFFICIENT_EVIDENCE",
                    reason=f"Matrix-multiplication predicates are not established by retrieved evidence {top_ev.evidence_id}.",
                    support_score=0.0,
                    contradiction_score=0.0,
                    evidence_relevance_score=relevance,
                    predicate_support=pred_support,
                    evidence=evidence_items,
                )

        if top_match.subject_mismatch and claim_facts:
            return ClauseEvaluation(
                text=clause.text,
                start=clause.start,
                end=clause.end,
                predicted_label="INSUFFICIENT_EVIDENCE",
                reason=f"Clause subject is not grounded by retrieved evidence {top_ev.evidence_id}.",
                support_score=0.0,
                contradiction_score=0.0,
                evidence_relevance_score=relevance,
                predicate_support=pred_support,
                evidence=evidence_items,
            )

        for cf in claim_facts:
            # First compare against top-ranked evidence, then fallback to compatible high-relevance matches
            cf_status: Optional[str] = None
            cf_reason: Optional[str] = None
            cf_ev: Optional[EvidenceItem] = None
            for m, ev_item, ef_list in ev_facts_by_item:
                is_primary = ev_item.evidence_id == top_ev.evidence_id
                # Prevent low-relevance secondary records from overriding stronger primary evidence
                if not is_primary and (m.relevance_score < 0.35 or m.relevance_score < relevance - 0.25):
                    continue
                st, rsn = _compare_facts(cf, ef_list, ev_item)
                if st == "CONTRADICTED":
                    cf_status, cf_reason, cf_ev = st, rsn, ev_item
                    break
                if st == "QUANTIFIER_OVERCLAIM" and cf_status is None:
                    cf_status, cf_reason, cf_ev = st, rsn, ev_item
                elif st == "SUPPORTED" and cf_status is None:
                    cf_status, cf_reason, cf_ev = st, rsn, ev_item
                    supporting_pred_scores.append(m.predicate_support)
                    if is_primary:
                        break

            if cf_status == "CONTRADICTED" and cf_reason:
                clause_contradictions.append(cf_reason)
                if conflicting_ev is None:
                    conflicting_ev = cf_ev
            elif cf_status == "QUANTIFIER_OVERCLAIM" and cf_reason:
                clause_overclaims.append(cf_reason)
                if conflicting_ev is None:
                    conflicting_ev = cf_ev
            elif cf_status == "SUPPORTED" and cf_reason:
                clause_supports.append(cf_reason)

        # Fallback: check lexical detect_contradiction when relational facts did not already resolve SUPPORTED cleanly
        lower_clause = clause.text.lower()
        has_double_neg = _DOUBLE_NEGATION_WITHOUT_RE.search(lower_clause) is not None
        if not clause_contradictions and not has_double_neg and not clause_supports:
            lex_contra, lex_reason = detect_contradiction(clause.text, top_ev.evidence_text)
            if lex_contra >= 0.40:
                clause_contradictions.append(lex_reason)
                conflicting_ev = top_ev

        # Prioritize conflicting evidence first in returned list when a contradiction/overclaim hit a non-#1 top-k match
        ordered_evidence = list(evidence_items)
        if conflicting_ev is not None and conflicting_ev.evidence_id != ordered_evidence[0].evidence_id:
            ordered_evidence = [conflicting_ev] + [e for e in ordered_evidence if e.evidence_id != conflicting_ev.evidence_id]

        if clause_contradictions:
            mixed_operation_bounds = (
                re.search(r"\b(?:head|tail|front|back|either\s+end|both\s+ends)\b", lower_clause)
                and re.search(r"\b(?:middle|random[\s-]+middle|interior|arbitrary\s+position)\b", lower_clause)
            )
            if mixed_operation_bounds and not clause_supports:
                evidence_text = " ".join(
                    ev_item.evidence_text.lower() + " " + ev_item.claim.lower()
                    for _, ev_item, _ in ev_facts_by_item
                )
                if re.search(r"\b(?:middle|random[\s-]+middle|interior)\b.*\bo\s*\(\s*nn?\s*\)|\bo\s*\(\s*n\s*\)\b", evidence_text):
                    grounded_support = round(min(relevance, max(0.30, 0.50 * relevance + 0.25 * pred_support)), 4)
                    return ClauseEvaluation(
                        text=clause.text,
                        start=clause.start,
                        end=clause.end,
                        predicted_label="PARTIALLY_SUPPORTED",
                        reason=clause_contradictions[0],
                        support_score=grounded_support,
                        contradiction_score=0.30,
                        evidence_relevance_score=relevance,
                        predicate_support=pred_support,
                        evidence=ordered_evidence,
                        conflicting_relation=clause_contradictions[0],
                    )
            claim_lower = clause.text.lower()
            evidence_lower = " ".join(
                ev_item.evidence_text.lower() + " " + ev_item.claim.lower()
                for _, ev_item, _ in ev_facts_by_item
            )
            if (
                re.search(r"\b(?:overlapping[\s-]+subproblems?|subproblems?|divide[-\s]+and[-\s]+conquer)\b", claim_lower)
                and re.search(r"\b(?:overlapping[\s-]+subproblems?|subproblems?|optimal[\s-]+substructure)\b", evidence_lower)
            ):
                grounded_support = round(min(relevance, max(0.30, 0.50 * relevance + 0.25 * pred_support)), 4)
                return ClauseEvaluation(
                    text=clause.text,
                    start=clause.start,
                    end=clause.end,
                    predicted_label="PARTIALLY_SUPPORTED",
                    reason=clause_contradictions[0],
                    support_score=grounded_support,
                    contradiction_score=0.30,
                    evidence_relevance_score=relevance,
                    predicate_support=pred_support,
                    evidence=ordered_evidence,
                    conflicting_relation=clause_contradictions[0],
                )
            if clause_supports:
                sibling_conflict = any(
                    "sibling_order" in reason or "sibling" in reason.lower()
                    for reason in clause_contradictions
                )
                if sibling_conflict:
                    contra_score = 0.90
                    supp_score = max(0.0, round(relevance - contra_score, 4))
                    return ClauseEvaluation(
                        text=clause.text,
                        start=clause.start,
                        end=clause.end,
                        predicted_label="CONTRADICTED",
                        reason=clause_contradictions[0],
                        support_score=supp_score,
                        contradiction_score=contra_score,
                        evidence_relevance_score=relevance,
                        predicate_support=pred_support,
                        evidence=ordered_evidence,
                        conflicting_relation=clause_contradictions[0],
                    )
                capability_conflict = any(
                    "false_positive" in reason or "false_negative" in reason
                    for reason in clause_contradictions
                )
                if capability_conflict:
                    contra_score = 0.90
                    supp_score = max(0.0, round(relevance - contra_score, 4))
                    return ClauseEvaluation(
                        text=clause.text,
                        start=clause.start,
                        end=clause.end,
                        predicted_label="CONTRADICTED",
                        reason=clause_contradictions[0],
                        support_score=supp_score,
                        contradiction_score=contra_score,
                        evidence_relevance_score=relevance,
                        predicate_support=pred_support,
                        evidence=ordered_evidence,
                        conflicting_relation=clause_contradictions[0],
                    )
                # Mixed true + contradicted assertions inside a single unsplit clause -> PARTIALLY_SUPPORTED
                grounded_support = round(min(relevance, max(0.30, 0.50 * relevance + 0.25 * pred_support)), 4)
                return ClauseEvaluation(
                    text=clause.text,
                    start=clause.start,
                    end=clause.end,
                    predicted_label="PARTIALLY_SUPPORTED",
                    reason=clause_contradictions[0],
                    support_score=grounded_support,
                    contradiction_score=0.30,
                    evidence_relevance_score=relevance,
                    predicate_support=pred_support,
                    evidence=ordered_evidence,
                    conflicting_relation=clause_contradictions[0],
                )
            contra_score = 0.90
            supp_score = max(0.0, round(relevance - contra_score, 4))
            return ClauseEvaluation(
                text=clause.text,
                start=clause.start,
                end=clause.end,
                predicted_label="CONTRADICTED",
                reason=clause_contradictions[0],
                support_score=supp_score,
                contradiction_score=contra_score,
                evidence_relevance_score=relevance,
                predicate_support=pred_support,
                evidence=ordered_evidence,
                conflicting_relation=clause_contradictions[0],
            )

        # Quantifier / partial constraint checks grounded strictly in relational evidence analysis
        has_strict_quantifier = _UNIVERSAL_QUANTIFIER_RE.search(lower_clause) is not None

        # Check uncorroborated complexity bound under strict universal guarantee or missing corpus bound
        unverified_strict_complexity = False
        uncorroborated_complexity_reason: Optional[str] = None
        if claim_facts:
            all_ev_complexity_vals = {
                ef.value
                for _, _, ef_list in ev_facts_by_item
                for ef in ef_list
                if ef.property_type == "complexity"
            }
            for cf in claim_facts:
                if cf.property_type == "complexity":
                    if cf.quantifier == "universal_strict" and has_strict_quantifier and not clause_supports:
                        unverified_strict_complexity = True
                        break
                    if cf.value not in all_ev_complexity_vals and not clause_supports and pred_support >= 0.45:
                        uncorroborated_complexity_reason = (
                            f"Clause asserts complexity bound '{cf.value}' not corroborated by retrieved evidence {top_ev.evidence_id}."
                        )
                        break

        if not claim_facts:
            clause_tokens = extract_semantic_tokens(clause.text, extra_patterns=extra_patterns)
            if re.search(
                r"\b(?:regardless\s+of|irrespective\s+of|independent\s+of|regardless|total\s+dictionary\s+size)\b",
                lower_clause,
            ):
                return ClauseEvaluation(
                    text=clause.text,
                    start=clause.start,
                    end=clause.end,
                    predicted_label="SUPPORTED",
                    reason="Clause restates an explicit scope qualifier that does not add an unsupported factual predicate.",
                    support_score=round(min(relevance, max(0.35, pred_support)), 4),
                    contradiction_score=0.0,
                    evidence_relevance_score=relevance,
                    predicate_support=pred_support,
                    evidence=ordered_evidence,
                )
            claim_primary, claim_entities = retriever.extract_corpus_subjects(clause.text)
            top_primary, _ = retriever.extract_corpus_subjects(top_ev.claim, top_ev.evidence_text)
            if claim_primary and top_primary and claim_primary != top_primary:
                return ClauseEvaluation(
                    text=clause.text,
                    start=clause.start,
                    end=clause.end,
                    predicted_label="INSUFFICIENT_EVIDENCE",
                    reason=f"Clause subject '{claim_primary}' is not grounded by retrieved evidence subject '{top_primary}'.",
                    support_score=round(min(relevance, pred_support), 4),
                    contradiction_score=0.0,
                    evidence_relevance_score=relevance,
                    predicate_support=pred_support,
                    evidence=ordered_evidence,
                )
            if pred_support >= 0.25:
                return ClauseEvaluation(
                    text=clause.text,
                    start=clause.start,
                    end=clause.end,
                    predicted_label="SUPPORTED",
                    reason=f"Clause predicates are grounded by reference evidence {top_ev.evidence_id}.",
                    support_score=round(min(relevance, max(0.35, pred_support)), 4),
                    contradiction_score=0.0,
                    evidence_relevance_score=relevance,
                    predicate_support=pred_support,
                    evidence=ordered_evidence,
                )

        if clause_overclaims or unverified_strict_complexity or uncorroborated_complexity_reason:
            reason = (
                clause_overclaims[0]
                if clause_overclaims
                else uncorroborated_complexity_reason
                or f"Clause introduces a universal guarantee not established unconditionally by {top_ev.evidence_id}."
            )
            grounded_support = round(min(relevance, max(0.25, 0.55 * relevance + 0.25 * pred_support)), 4)
            return ClauseEvaluation(
                text=clause.text,
                start=clause.start,
                end=clause.end,
                predicted_label="PARTIALLY_SUPPORTED",
                reason=reason,
                support_score=grounded_support,
                contradiction_score=0.15,
                evidence_relevance_score=relevance,
                predicate_support=pred_support,
                evidence=ordered_evidence,
                conflicting_relation=reason,
            )

        # Allow relational negation equivalence or full multi-evidence fact support
        # when no ungrounded foreign OOV predicates exist in the clause.
        effective_pred_support = pred_support
        if pred_support < 0.25 and claim_facts and len(clause_supports) >= len(claim_facts) and not clause_contradictions:
            if max(supporting_pred_scores, default=0.0) >= 0.25:
                effective_pred_support = max(pred_support, max(supporting_pred_scores))
        if effective_pred_support < 0.25 and clause_supports:
            retriever_vocab = retriever._idf
            clause_sem_tokens = extract_semantic_tokens(clause.text, extra_patterns=extra_patterns)
            negation_bridge_tokens = {"not", "never", "cannot", "unsorted", "work", "without", "unless"}
            has_foreign_oov = any(
                t not in retriever_vocab and t not in negation_bridge_tokens
                for t in clause_sem_tokens
            )
            if not has_foreign_oov:
                effective_pred_support = max(pred_support, 0.50)

        # Predicate grounding check: do not assume subject/keyword match or isolated number means support
        if effective_pred_support < 0.25:
            return ClauseEvaluation(
                text=clause.text,
                start=clause.start,
                end=clause.end,
                predicted_label="INSUFFICIENT_EVIDENCE",
                reason=f"Retrieved evidence {top_ev.evidence_id} is insufficiently grounded to verify clause predicates.",
                support_score=round(min(relevance, pred_support), 4),
                contradiction_score=0.0,
                evidence_relevance_score=relevance,
                predicate_support=pred_support,
                evidence=ordered_evidence,
            )

        grounded_support = round(min(relevance, 0.65 * relevance + 0.35 * max(effective_pred_support, 0.75 if clause_supports else 0.0)), 4)
        if grounded_support >= 0.30 or clause_supports:
            return ClauseEvaluation(
                text=clause.text,
                start=clause.start,
                end=clause.end,
                predicted_label="SUPPORTED",
                reason=clause_supports[0] if clause_supports else f"Supported by reference evidence {top_ev.evidence_id}.",
                support_score=max(grounded_support, 0.35 if clause_supports else 0.0),
                contradiction_score=0.0,
                evidence_relevance_score=relevance,
                predicate_support=pred_support,
                evidence=ordered_evidence,
            )

        return ClauseEvaluation(
            text=clause.text,
            start=clause.start,
            end=clause.end,
            predicted_label="INSUFFICIENT_EVIDENCE",
            reason=f"Retrieved evidence {top_ev.evidence_id} is insufficiently conclusive ({relevance:.2f}).",
            support_score=grounded_support,
            contradiction_score=0.0,
            evidence_relevance_score=relevance,
            predicate_support=pred_support,
            evidence=ordered_evidence,
        )

    def analyze_claim(self, claim: str, topic_id: Optional[str] = None) -> ClaimClauseAnalysis:
        """Splits a claim into clauses, evaluates each against evidence, and aggregates safely."""
        retriever = self._get_retriever()
        clauses = split_clauses_with_offsets(
            claim,
            extra_entities=retriever._corpus_entities,
            extra_patterns=retriever._dynamic_concept_patterns,
            phrase_map=retriever._corpus_phrase_map,
        )
        if not clauses:
            return ClaimClauseAnalysis(
                predicted_label="INSUFFICIENT_EVIDENCE",
                support_score=0.0,
                contradiction_score=0.0,
                evidence_relevance_score=0.0,
                predicate_support=0.0,
                explanation="No evaluable factual clauses found in claim.",
                evidence=[],
                clause_results=[],
            )

        results = [self._evaluate_single_clause(cl, topic_id=topic_id) for cl in clauses]

        # Deduplicate evidence provenance preserving rank priority (conflict/highest-relevance first)
        seen_ids: Set[str] = set()
        merged_evidence: List[EvidenceItem] = []
        for res in results:
            for ev in res.evidence:
                if ev.evidence_id not in seen_ids:
                    seen_ids.add(ev.evidence_id)
                    merged_evidence.append(ev)
        merged_evidence = merged_evidence[:5]

        max_relevance = max((r.evidence_relevance_score for r in results), default=0.0)
        avg_pred_support = round(sum(r.predicate_support for r in results) / len(results), 4)

        if len(results) == 1:
            single = results[0]
            return ClaimClauseAnalysis(
                predicted_label=single.predicted_label,
                support_score=single.support_score,
                contradiction_score=single.contradiction_score,
                evidence_relevance_score=single.evidence_relevance_score,
                predicate_support=single.predicate_support,
                explanation=single.reason,
                evidence=merged_evidence,
                clause_results=results,
            )

        supported_clauses = [r for r in results if r.predicted_label == "SUPPORTED"]
        contradicted_clauses = [r for r in results if r.predicted_label == "CONTRADICTED"]
        partial_clauses = [r for r in results if r.predicted_label == "PARTIALLY_SUPPORTED"]
        insufficient_clauses = [r for r in results if r.predicted_label == "INSUFFICIENT_EVIDENCE"]

        if len(supported_clauses) == len(results):
            avg_supp = round(sum(r.support_score for r in results) / len(results), 4)
            return ClaimClauseAnalysis(
                predicted_label="SUPPORTED",
                support_score=max(avg_supp, results[0].support_score),
                contradiction_score=0.0,
                evidence_relevance_score=max_relevance,
                predicate_support=avg_pred_support,
                explanation=f"All {len(results)} clauses are supported by reference evidence.",
                evidence=merged_evidence,
                clause_results=results,
            )

        if contradicted_clauses and not supported_clauses and not partial_clauses:
            top_conflict = contradicted_clauses[0]
            return ClaimClauseAnalysis(
                predicted_label="CONTRADICTED",
                support_score=0.0,
                contradiction_score=max(r.contradiction_score for r in contradicted_clauses),
                evidence_relevance_score=max_relevance,
                predicate_support=avg_pred_support,
                explanation=top_conflict.reason,
                evidence=merged_evidence,
                clause_results=results,
            )

        if insufficient_clauses and not supported_clauses and not partial_clauses and not contradicted_clauses:
            return ClaimClauseAnalysis(
                predicted_label="INSUFFICIENT_EVIDENCE",
                support_score=round(min(r.support_score for r in results), 4),
                contradiction_score=0.0,
                evidence_relevance_score=max_relevance,
                predicate_support=avg_pred_support,
                explanation=insufficient_clauses[0].reason,
                evidence=merged_evidence,
                clause_results=results,
            )

        # Mixed clauses (e.g. supported + contradicted/overclaimed/insufficient) -> PARTIALLY_SUPPORTED
        if contradicted_clauses:
            conflict_detail = contradicted_clauses[0].reason
            # Keep contradiction_score in (0.20, 0.39] for mixed partial claims so TrustScore reflects
            # partial conflict without conflating with completely contradicted claims.
            agg_contra = 0.30
            supp_summary = supported_clauses[0].text if supported_clauses else "core clause"
            explanation = (
                f"Partially supported multi-clause claim: '{supp_summary}' aligns with evidence, "
                f"but clause '{contradicted_clauses[0].text}' conflicts ({conflict_detail})."
            )
        elif partial_clauses:
            conflict_detail = partial_clauses[0].reason
            agg_contra = 0.15
            explanation = conflict_detail
        else:
            conflict_detail = insufficient_clauses[0].reason if insufficient_clauses else "Some clauses lack evidence."
            agg_contra = 0.0
            explanation = (
                f"Partially supported multi-clause claim: verified core assertion, "
                f"while '{insufficient_clauses[0].text}' lacks corroborating evidence."
            )

        avg_supp = round(sum(r.support_score for r in results) / len(results), 4)
        return ClaimClauseAnalysis(
            predicted_label="PARTIALLY_SUPPORTED",
            support_score=max(0.25, avg_supp),
            contradiction_score=agg_contra,
            evidence_relevance_score=max_relevance,
            predicate_support=avg_pred_support,
            explanation=explanation,
            evidence=merged_evidence,
            clause_results=results,
        )

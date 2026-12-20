"""Text normalization, lexical similarity, and contradiction detection utilities."""

import re
from typing import Dict, List, Set, Tuple

STOPWORDS: Set[str] = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "and", "but", "if", "or",
    "because", "as", "until", "while", "of", "at", "by", "for", "with",
    "about", "against", "between", "into", "through", "during", "before",
    "after", "above", "below", "to", "from", "up", "down", "in", "out",
    "on", "off", "over", "under", "again", "further", "then", "once",
    "here", "there", "when", "where", "why", "how", "all", "any", "both",
    "each", "few", "more", "most", "other", "some", "such", "only", "own",
    "same", "so", "than", "too", "very", "can", "will", "just", "should", "now"
}

# Opposing concept pairs for explicit contradiction detection
OPPOSING_TERM_GROUPS: List[Tuple[Set[str], Set[str]]] = [
    ({"lifo", "lastinfirstout", "lastin", "most recently inserted", "most recently added", "most recent"}, {"fifo", "firstinfirstout", "firstin", "oldest inserted", "first inserted"}),
    ({"contiguous", "adjacent"}, {"disconnected", "scattered", "random", "heap addresses"}),
    ({"sorted"}, {"unsorted", "random arrays", "random input"}),
    ({"o(1)", "constant time", "constant"}, {"o(n^2)", "quadratic", "linear"}),
    ({"o(n log n)", "on log n"}, {"o(1)", "constant time"}),
    ({"smaller", "less"}, {"larger", "greater", "bigger"}),
    ({"queue", "fifo queue"}, {"lifo stack", "stack data structure"}),
]


def normalize_text(text: str) -> str:
    """Converts text to lowercase, strips punctuation, and normalizes whitespace."""
    if not text:
        return ""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s\-\(\)\.]", "", text)
    return " ".join(text.split())


def extract_tokens(text: str) -> Set[str]:
    """Tokenizes normalized text into a set of meaningful terms excluding basic stopwords."""
    norm = normalize_text(text)
    words = norm.split()
    return {w for w in words if w not in STOPWORDS}


def extract_bigrams(text: str) -> Set[str]:
    """Extracts adjacent token pairs (bigrams) deterministically in original word order."""
    norm = normalize_text(text)
    tokens = [w for w in norm.split() if w not in STOPWORDS]
    return {f"{tokens[i]} {tokens[i+1]}" for i in range(len(tokens) - 1)}


def compute_lexical_similarity(claim: str, evidence_text: str) -> float:
    """Computes token Jaccard + bigram similarity score between claim and evidence [0.0 - 1.0]."""
    tokens1 = extract_tokens(claim)
    tokens2 = extract_tokens(evidence_text)

    if not tokens1 or not tokens2:
        return 0.0

    unigram_jaccard = len(tokens1.intersection(tokens2)) / len(tokens1.union(tokens2))
    
    bigrams1 = extract_bigrams(claim)
    bigrams2 = extract_bigrams(evidence_text)
    bigram_jaccard = (len(bigrams1.intersection(bigrams2)) / len(bigrams1.union(bigrams2))) if (bigrams1 and bigrams2) else 0.0

    score = 0.6 * unigram_jaccard + 0.4 * bigram_jaccard

    # Key terminology match boost
    claim_norm = normalize_text(claim)
    ev_norm = normalize_text(evidence_text)
    
    key_phrases = [
        "contiguous memory", "constant time", "o(1)", "lifo", "fifo",
        "logarithmic time", "o(log n)", "o(n log n)", "binary search",
        "hash table", "binary search tree", "linked list", "overlapping subproblems",
        "optimal substructure", "base case", "queue", "stack", "breadth-first", "depth-first"
    ]

    matched_phrases = [kp for kp in key_phrases if (kp in claim_norm and kp in ev_norm)]
    boost = len(matched_phrases) * 0.18

    return min(1.0, round(score + boost, 4))


def _contains_term(norm_text: str, term: str) -> bool:
    """Checks whether a term or phrase appears at token boundaries inside normalized text."""
    if not term or not norm_text:
        return False
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", norm_text) is not None


_NEG_WORDS: Set[str] = {
    "not", "never", "neither", "no", "none", "nothing", "nowhere",
    "cannot", "cant", "doesnt", "dont", "isnt", "arent", "wont",
    "zero", "without", "forbids", "forbid", "forbidding", "rejects", "reject",
    "avoids", "avoid", "impossible", "unrelated", "nonnegative",
}


def _clause_has_negation(clause_norm: str) -> bool:
    """Checks whether a single normalized clause carries explicit negative or prohibitive polarity."""
    # 'without exception' is a universal quantifier phrase, not negative polarity
    cleaned = re.sub(r"\bwithout\s+exception\b", "", clause_norm)
    words = cleaned.replace("'", "").split()
    return any(w in _NEG_WORDS for w in words)


def _split_evidence_clauses(evidence_text: str) -> List[str]:
    """Splits evidence text into individual polarity-coherent clauses."""
    parts = re.split(r"[:.;]+|,\s+(?:whereas|while|but|though|although|however)\s+", evidence_text)
    return [p.strip() for p in parts if p and len(p.strip()) >= 4]


def detect_contradiction(claim: str, evidence_text: str) -> Tuple[float, str]:
    """Evaluates semantic negation and opposing term cues between claim and evidence.

    Returns (contradiction_score, contradiction_reason).
    """
    claim_norm = normalize_text(claim).replace("-", "")
    ev_norm = normalize_text(evidence_text).replace("-", "")

    # 1. Check opposing technical terms at token boundaries (prevents e.g. 'sorted' matching inside 'unsorted')
    for group_a, group_b in OPPOSING_TERM_GROUPS:
        claim_a = any(_contains_term(claim_norm, term) for term in group_a)
        claim_b = any(_contains_term(claim_norm, term) for term in group_b)
        ev_a = any(_contains_term(ev_norm, term) for term in group_a)
        ev_b = any(_contains_term(ev_norm, term) for term in group_b)

        # If evidence contains BOTH terms (e.g. O(1) average and O(n) worst-case), evidence supports claim_a and is not an absolute contradiction
        if (ev_a and ev_b) or (claim_a and claim_b):
            continue

        if (claim_a and ev_b and not claim_b) or (claim_b and ev_a and not claim_a):
            t_claim = next(t for t in (group_a if claim_a else group_b) if _contains_term(claim_norm, t))
            t_ev = next(t for t in (group_b if claim_a else group_a) if _contains_term(ev_norm, t))
            return 0.90, f"Direct technical contradiction detected: claim asserts '{t_claim}' whereas evidence asserts '{t_ev}'."

    # 2. Clause-level polarity comparison: evaluate claim against the best-matching evidence clause
    claim_tokens = extract_tokens(claim)
    claim_raw_words = set(claim_norm.split())
    has_outer_neg = any(
        w in claim_raw_words
        for w in {"not", "never", "no", "cannot", "cant", "doesnt", "dont", "isnt", "arent", "wont"}
    )
    has_double_neg_without = has_outer_neg and any(w in claim_raw_words for w in {"without", "unless"})
    has_opposite_negation = _contains_term(claim_norm, "opposite of")
    claim_negated = (has_opposite_negation or _clause_has_negation(claim_norm)) and not has_double_neg_without

    ev_clauses = _split_evidence_clauses(evidence_text) or [evidence_text]
    best_ev_clause: Optional[str] = None
    best_shared = 0
    for ec in ev_clauses:
        ec_tokens = extract_tokens(ec)
        shared = len((claim_tokens.intersection(ec_tokens)) - _NEG_WORDS)
        if shared > best_shared:
            best_shared = shared
            best_ev_clause = ec

    if best_ev_clause is not None and best_shared >= 2:
        ec_norm = normalize_text(best_ev_clause).replace("-", "")
        ev_negated = _clause_has_negation(ec_norm)
        # Only flag contradiction when claim and best-matching evidence clause hold OPPOSITE polarities
        if claim_negated != ev_negated:
            if claim_negated:
                return 0.80, "Claim explicitly negates a concept established affirmatively in evidence."
            # Affirmative claim vs negative evidence: avoid false contradiction from unrelated relative clauses
            # (e.g. 'whose order is not given by physical placement' when claim discusses pointers)
            ec_words = ec_norm.replace("'", "").split()
            strong_prohib = {"never", "cannot", "cant", "zero", "forbids", "forbid", "forbidding", "rejects", "reject", "impossible", "avoids", "avoid"}
            has_strong_prohib = any(w in strong_prohib for w in ec_words)
            neg_idx = next((i for i, w in enumerate(ec_words) if w in _NEG_WORDS), len(ec_words))
            neg_scope_tokens = {w for w in ec_words[neg_idx + 1 :] if w not in STOPWORDS and w not in _NEG_WORDS}
            scope_overlap = len(claim_tokens.intersection(neg_scope_tokens))
            if has_strong_prohib or scope_overlap >= 2:
                return 0.80, "Claim affirms a condition explicitly negated or excluded in evidence."

    return 0.0, ""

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
    """Extracts adjacent token pairs (bigrams) for phrase matching."""
    tokens = list(extract_tokens(text))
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


def detect_contradiction(claim: str, evidence_text: str) -> Tuple[float, str]:
    """Evaluates semantic negation and opposing term cues between claim and evidence.
    
    Returns (contradiction_score, contradiction_reason).
    """
    claim_norm = normalize_text(claim).replace("-", "")
    ev_norm = normalize_text(evidence_text).replace("-", "")

    # 1. Check opposing technical terms
    for group_a, group_b in OPPOSING_TERM_GROUPS:
        claim_a = any(term in claim_norm for term in group_a)
        claim_b = any(term in claim_norm for term in group_b)
        ev_a = any(term in ev_norm for term in group_a)
        ev_b = any(term in ev_norm for term in group_b)

        # If evidence contains BOTH terms (e.g. O(1) average and O(n) worst-case), evidence supports claim_a and is not an absolute contradiction
        if (ev_a and ev_b) or (claim_a and claim_b):
            continue

        if (claim_a and ev_b and not claim_b) or (claim_b and ev_a and not claim_a):
            t_claim = next(t for t in (group_a if claim_a else group_b) if t in claim_norm)
            t_ev = next(t for t in (group_b if claim_a else group_a) if t in ev_norm)
            return 0.90, f"Direct technical contradiction detected: claim asserts '{t_claim}' whereas evidence asserts '{t_ev}'."


    # 2. Check claim-specific explicit negation
    claim_tokens = extract_tokens(claim)
    ev_tokens = extract_tokens(evidence_text)

    claim_negations = {"not", "never", "unrelated", "no", "opposite"}
    if any(neg in claim_tokens for neg in claim_negations):
        shared_concepts = (claim_tokens.intersection(ev_tokens)) - claim_negations
        if len(shared_concepts) >= 2:
            return 0.80, "Claim explicitly negates a concept established affirmatively in evidence."


    return 0.0, ""

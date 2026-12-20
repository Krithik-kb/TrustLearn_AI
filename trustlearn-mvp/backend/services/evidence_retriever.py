"""Subject-Aware Semantic Evidence Retrieval Engine (PS-2).

Combines canonical technical notation & concept normalization, corpus BM25,
TF-IDF cosine similarity, grammatical primary-subject/entity alignment, and
predicate grounding checks using purely offline, deterministic, CPU-only math.

ANTI-DATA-LEAKAGE GUARANTEE:
This module strictly consumes the evidence corpus (e.g. datasets/evidence.csv or
caller-injected records). It NEVER reads or references verification benchmarks or
ground-truth labels.
"""

from collections import Counter
from dataclasses import dataclass
import math
import re
from typing import Dict, List, Optional, Set, Tuple

from backend.utils.text_similarity import STOPWORDS


# Canonical complexity notations ordered from longest/most-specific to shortest
COMPLEXITY_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bo\s*\(\s*n\s*(?:\*\s*log|\s+log|log)\s*n\s*\)"), "complexity_o_n_log_n"),
    (re.compile(r"\bo\s*\(\s*log\s*n\s*\)"), "complexity_o_log_n"),
    (re.compile(r"\bo\s*\(\s*n\s*(?:\^2|²|\*\*2|2)\s*\)"), "complexity_o_n2"),
    (re.compile(r"\bo\s*\(\s*1\s*\)"), "complexity_o_1"),
    (re.compile(r"\bo\s*\(\s*n\s*\)"), "complexity_o_n"),
]

COMPLEXITY_PHRASE_MAP: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bconstant[\s-]+time\b"), "complexity_o_1"),
    (re.compile(r"\blogarithmic\s+time\b"), "complexity_o_log_n"),
    (re.compile(r"\blinear\s+time\b"), "complexity_o_n"),
    (re.compile(r"\bquadratic\s+time\b"), "complexity_o_n2"),
]

# Multi-word & canonical CS concept phrases mapped longest-first
COMPOUND_CONCEPT_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\binsertion[\s-]+sort\b"), "insertion_sort"),
    (re.compile(r"\bbloom[\s-]+filters?\b"), "bloom_filter"),
    (re.compile(r"\bstring[\s-]+builder\b"), "string_builder"),
    (re.compile(r"\bbinary[\s-]+min[\s-]+heaps?\b"), "min_heap"),
    (re.compile(r"\bmin[\s-]+heaps?\b"), "min_heap"),
    (re.compile(r"\bseparate[\s-]+chaining\b"), "separate_chaining"),
    (re.compile(r"\bdouble[\s-]+ended[\s-]+queues?\b"), "deque"),
    (re.compile(r"\bdeques?\b"), "deque"),
    (re.compile(r"\bavl[\s-]+trees?\b"), "avl_tree"),
    (re.compile(r"\btries?\b"), "trie"),
    (re.compile(r"\bmatrix[\s-]+multiplication\b"), "matrix_multiplication"),
    (re.compile(r"\bbinary[\s-]+search[\s-]+trees?\b"), "binary_search_tree"),
    (re.compile(r"\bbst(?:s)?\b"), "binary_search_tree"),
    (re.compile(r"\bred[\s-]+black[\s-]+trees?\b"), "red_black_tree"),
    (re.compile(r"\bb[\s-]+trees?\b"), "b_tree"),
    (re.compile(r"\bbinary[\s-]+trees?\b"), "binary_tree"),
    (re.compile(r"\bbreadth[\s-]+first(?:\s+search)?\b"), "breadth_first_search"),
    (re.compile(r"\bbfs\b"), "breadth_first_search"),
    (re.compile(r"\bdepth[\s-]+first(?:\s+(?:search|traversal))?\b"), "depth_first_search"),
    (re.compile(r"\bdfs\b"), "depth_first_search"),
    (re.compile(r"\bbinary[\s-]+search\b"), "binary_search"),
    (re.compile(r"\b(?:linear|sequential)[\s-]+search\b"), "linear_search"),
    (re.compile(r"\bmerge[\s-]?sorts?\b"), "merge_sort"),
    (re.compile(r"\bquick[\s-]?sorts?\b"), "quick_sort"),
    (re.compile(r"\bbubble[\s-]?sorts?\b"), "bubble_sort"),
    (re.compile(r"\bpriority[\s-]+queues?\b"), "priority_queue"),
    (re.compile(r"\bopen[\s-]+addressing\b"), "open_addressing"),
    (re.compile(r"\b(?:singly|doubly)?\s*linked[\s-]+lists?\b"), "linked_list"),
    (re.compile(r"\bhash[\s-]?(?:tables?|maps?)\b"), "hash_table"),
    (re.compile(r"\bdynamic[\s-]+programming\b"), "dynamic_programming"),
    (re.compile(r"\bstack[\s-]+overflow\b"), "stack_overflow"),
    (re.compile(r"\bcall[\s-]+stack\b"), "call_stack"),
    (re.compile(r"\bin[\s-]?order(?:\s+traversal)?\b"), "inorder_traversal"),
    (re.compile(r"\btail[\s-]+call\b"), "tail_call"),
    (re.compile(r"\bbase[\s-]+cases?\b"), "base_case"),
    (re.compile(r"\blast[\s-]+in[\s-]+first[\s-]+out\b"), "lifo"),
    (re.compile(r"\bfirst[\s-]+in[\s-]+first[\s-]+out\b"), "fifo"),
    (re.compile(r"\bworst[\s-]+case\b"), "worst_case"),
    (re.compile(r"\baverage[\s-]+case\b"), "average_case"),
    (re.compile(r"\btop[\s-]+down\b"), "top_down"),
    (re.compile(r"\bbottom[\s-]+up\b"), "bottom_up"),
    (re.compile(r"\bmemoiz(?:e|ation)\b"), "memoization"),
    (re.compile(r"\brecurs(?:ion|ive|ively|ing|e)\b"), "recursion"),
]

# Primary entity vocabulary ordered carefully after compound phrase canonicalization
PRIMARY_SUBJECT_ENTITIES: Set[str] = {
    "insertion_sort",
    "bloom_filter",
    "string_builder",
    "min_heap",
    "separate_chaining",
    "deque",
    "avl_tree",
    "trie",
    "matrix_multiplication",
    "binary_search_tree",
    "red_black_tree",
    "b_tree",
    "binary_tree",
    "breadth_first_search",
    "depth_first_search",
    "binary_search",
    "linear_search",
    "merge_sort",
    "quick_sort",
    "bubble_sort",
    "priority_queue",
    "open_addressing",
    "linked_list",
    "hash_table",
    "dynamic_programming",
    "stack_overflow",
    "memoization",
    "recursion",
    "inorder_traversal",
    "stack",
    "queue",
    "array",
    "string",
    "graph",
    "tree",
}

# Specialized child -> parent subject map (e.g. priority_queue is a specialized queue)
SPECIALIZED_PARENT_MAP: Dict[str, str] = {
    "priority_queue": "queue",
    "stack_overflow": "stack",
    "open_addressing": "hash_table",
    "memoization": "dynamic_programming",
    "binary_search_tree": "binary_tree",
    "red_black_tree": "tree",
    "b_tree": "tree",
}

# Safe morphological/lemma normalizations (never conflate sorted vs unsorted or mutable vs immutable)
LEMMA_MAP: Dict[str, str] = {
    "arrays": "array",
    "stacks": "stack",
    "queues": "queue",
    "lists": "list",
    "trees": "tree",
    "graphs": "graph",
    "strings": "string",
    "nodes": "node",
    "elements": "element",
    "items": "item",
    "keys": "key",
    "values": "value",
    "pointers": "pointer",
    "references": "reference",
    "addresses": "address",
    "locations": "location",
    "indices": "index",
    "indexes": "index",
    "operations": "operation",
    "algorithms": "algorithm",
    "orderings": "order",
    "ordering": "order",
    "ordered": "ordered",
    "orders": "order",
    "protocols": "protocol",
    "lookups": "lookup",
    "collisions": "collision",
    "buckets": "bucket",
    "entries": "entry",
    "subtrees": "subtree",
    "subproblems": "subproblem",
    "traversals": "traversal",
    "traversing": "traverse",
    "traverses": "traverse",
    "traversed": "traverse",
    "searches": "search",
    "searching": "search",
    "searched": "search",
    "deleting": "delete",
    "deletes": "delete",
    "deleted": "delete",
    "deletion": "delete",
    "deletions": "delete",
    "inserting": "insert",
    "inserts": "insert",
    "inserted": "insert",
    "insertion": "insert",
    "insertions": "insert",
    "accessing": "access",
    "accesses": "access",
    "accessed": "access",
    "shifting": "shift",
    "shifts": "shift",
    "shifted": "shift",
    "pushing": "push",
    "pushes": "push",
    "pushed": "push",
    "popping": "pop",
    "pops": "pop",
    "popped": "pop",
    "enqueued": "enqueue",
    "enqueues": "enqueue",
    "enqueuing": "enqueue",
    "dequeued": "dequeue",
    "dequeues": "dequeue",
    "dequeuing": "dequeue",
    "removing": "remove",
    "removes": "remove",
    "removed": "remove",
    "removal": "remove",
    "adding": "add",
    "adds": "add",
    "added": "add",
    "addition": "add",
    "entering": "enter",
    "enters": "enter",
    "entered": "enter",
    "exiting": "exit",
    "exits": "exit",
    "exited": "exit",
    "storing": "store",
    "stores": "store",
    "stored": "store",
    "storage": "store",
    "occupying": "occupy",
    "occupies": "occupy",
    "occupied": "occupy",
    "partitioning": "partition",
    "partitions": "partition",
    "partitioned": "partition",
    "concatenating": "concatenate",
    "concatenates": "concatenate",
    "concatenated": "concatenate",
    "concatenation": "concatenate",
    "mutating": "mutate",
    "mutates": "mutate",
    "mutated": "mutate",
    "requiring": "require",
    "requires": "require",
    "required": "require",
    "using": "use",
    "uses": "use",
    "used": "use",
    "utilizing": "use",
    "utilizes": "use",
    "utilized": "use",
    "achieves": "achieve",
    "achieved": "achieve",
    "achieving": "achieve",
    "provides": "provide",
    "providing": "provide",
    "guarantees": "guarantee",
    "guaranteeing": "guarantee",
    "guaranteed": "guarantee",
    "splitting": "split",
    "splits": "split",
    "inspecting": "inspect",
    "inspects": "inspect",
    "inspected": "inspect",
    "locating": "locate",
    "locates": "locate",
    "located": "locate",
    "exploring": "explore",
    "explores": "explore",
    "explored": "explore",
    "backtracking": "backtrack",
    "terminates": "terminate",
    "terminating": "terminate",
    "reduces": "reduce",
    "reducing": "reduce",
    "executes": "execute",
    "executing": "execute",
    "executed": "execute",
    "follows": "follow",
    "following": "follow",
    "runs": "run",
    "running": "run",
    "takes": "take",
    "taking": "take",
    "points": "point",
    "pointing": "point",
    "characters": "character",
    "objects": "object",
    "functions": "function",
    "variables": "variable",
    "structures": "structure",
    "collections": "collection",
    "steps": "step",
    "swaps": "swap",
    "swapping": "swap",
    "swapped": "swap",
    "compares": "compare",
    "comparing": "compare",
    "compared": "compare",
    "vertices": "vertex",
    "branches": "branch",
}

# General CS / paraphrase semantic equivalence clusters for recall without blurring polarity
SEMANTIC_EQUIV_GROUPS: List[Set[str]] = [
    {"contiguous", "consecutive", "adjacent"},
    {"locate", "find", "lookup"},
    {"inspect", "check", "compare"},
    {"remove", "pop", "exit", "dequeue"},
    {"add", "push", "enter", "enqueue"},
    {"opposite", "other"},
    {"protocol", "order", "sequence"},
    {"newest", "most_recently", "recent", "latest"},
    {"oldest", "earliest"},
    {"divide", "split", "divide_and_conquer"},
    {"pointer", "reference", "next"},
    {"element", "item", "entry", "entity"},
    {"array", "list", "collection"},
    {"root", "parent"},
    {"smaller", "less"},
    {"larger", "greater", "bigger"},
    {"branch", "subtree", "path"},
    {"achieve", "produce", "exhibit", "take", "run", "provide"},
    {"rely", "use", "utilize"},
    {"contain", "hold", "store"},
    {"immutable", "immutability"},
    {"subproblem", "sub_array"},
    {"sorted", "ordered"},
]

_SEMANTIC_SYNONYMS: Dict[str, Set[str]] = {}
for _grp in SEMANTIC_EQUIV_GROUPS:
    for _tok in _grp:
        _SEMANTIC_SYNONYMS.setdefault(_tok, set()).update(_grp - {_tok})

# Structural / filler tokens excluded from predicate grounding denominator
PREDICATE_FILLER_TOKENS: Set[str] = {
    "use", "run", "take", "has", "have", "get", "make", "give",
    "always", "even", "still", "well", "usually", "often", "within",
    "through", "onto", "around", "before", "after", "when", "whether",
    "whose", "whom", "which", "data", "structure", "value", "case",
    "according", "scenario", "scenarios", "performance", "manner",
    "process", "operate", "method", "technique", "approach",
}

# Generic nouns/gerunds allowed in subject phrase before the main relation verb
_GENERIC_SUBJECT_PREFIX_TOKENS: Set[str] = {
    "element", "item", "entry", "entity", "key", "value", "node", "index",
    "operation", "algorithm", "function", "data", "structure", "collection",
    "step", "computing", "deleting", "inserting", "accessing", "pushing", "popping",
}

# Preposition/filler tokens allowed before a primary subject entity
_RELATION_SPLIT_VERBS: Set[str] = {
    "is", "are", "was", "were", "has", "have", "use", "run", "take",
    "require", "store", "follow", "operate", "remove", "add", "push", "pop",
    "enqueue", "dequeue", "serve", "enter", "exit", "locate", "find",
    "achieve", "guarantee", "provide", "partition", "divide", "split",
    "explore", "traverse", "sort", "search", "delete", "insert", "access",
    "resolve", "optimize", "apply", "break", "reduce", "execute", "contain",
    "hold", "process", "work", "choose", "perform", "visit", "create",
    "allocate", "occupy", "consist", "organize", "mean",
}

RETRIEVAL_STOPWORDS: Set[str] = STOPWORDS | {"also", "its", "their", "them", "this", "that", "those", "these", "every", "whose", "upon", "into", "onto", "within", "without"}


_SUPERSCRIPT_TRANS = str.maketrans({"²": "^2", "³": "^3", "ⁿ": "^n", "¹": "^1", "⁰": "^0"})
_COMPLEXITY_GENERIC_RE = re.compile(
    r"\bo\s*\(\s*([^()]+(?:\([^()]*\)[^()]*)*)\s*\)",
    re.IGNORECASE,
)


def _normalize_generic_complexity(inner: str) -> Optional[str]:
    """Normalizes arbitrary asymptotic expressions inside O(...) into a canonical token."""
    expr = inner.translate(_SUPERSCRIPT_TRANS).lower().strip()
    expr = expr.replace("α", "alpha")
    expr = re.sub(r"\s+", " ", expr)
    if not expr or len(expr) > 32:
        return None
    if not re.search(r"[nvlk123]|alpha|log", expr):
        return None
    expr_compact = re.sub(r"\bv\s+e\b", "ve", expr)
    expr_compact = expr_compact.replace("**", "^").replace("*", "")
    slug = re.sub(r"[^a-z0-9]+", "_", expr_compact).strip("_")
    if not slug:
        return None
    return f"complexity_expr_{slug}"


# General technical subject discovery helpers (fast token-level, no regex overhead per query)
_SUBJECT_HEAD_NOUNS: Set[str] = {
    "algorithm", "sort", "tree", "heap", "search", "filter", "buffer", "builder",
    "table", "list", "array", "queue", "stack", "graph", "trie", "deque", "map",
    "forest", "multiplication", "fibonacci", "chaining", "probing", "hashing",
    "union", "find",
}
_ADJECTIVE_PREFIX_SKIP: Set[str] = {
    "a", "an", "the", "in", "on", "at", "by", "for", "with", "under", "when", "while",
    "well", "designed", "sorted", "unsorted", "fifo", "lifo", "full", "empty",
    "single", "singly", "doubly", "standard", "naive", "plain", "current", "new",
    "newly", "other", "another", "all", "each", "every", "both", "some", "many",
    "most", "any", "such", "same", "contiguous", "adjacent", "consecutive",
    "random", "arbitrary", "whole", "stored", "higher", "lower", "middle", "next",
    "previous", "alternative", "bit", "bucket", "rooted", "sub", "subtree", "child",
    "parent", "left", "right", "level", "fixed", "capacity",
}
_STANDALONE_DOMAIN_SUBJECTS: Set[str] = {
    "dijkstra", "bellman_ford", "heapsort", "trie", "deque", "fibonacci",
    "timsort", "strassen", "kruskal", "prim", "tarjan", "kmp",
}


def canonicalize_technical_text(
    text: str,
    extra_patterns: Optional[List[Tuple[re.Pattern[str], str]]] = None,
) -> str:
    """Canonicalizes CS notations, compound algorithm/data-structure names, and light inflection."""
    if not text:
        return ""
    clean = text.lower().strip().translate(_SUPERSCRIPT_TRANS)
    clean = clean.replace("most recently", "most_recently")

    for pattern, replacement in COMPLEXITY_PATTERNS:
        clean = pattern.sub(f" {replacement} ", clean)
    for pattern, replacement in COMPLEXITY_PHRASE_MAP:
        clean = pattern.sub(f" {replacement} ", clean)

    def _replace_generic_o(match: re.Match[str]) -> str:
        tok = _normalize_generic_complexity(match.group(1))
        return f" {tok} " if tok else match.group(0)

    clean = _COMPLEXITY_GENERIC_RE.sub(_replace_generic_o, clean)

    for pattern, replacement in COMPOUND_CONCEPT_PATTERNS:
        clean = pattern.sub(f" {replacement} ", clean)

    # Normalize hyphenated proper algorithm names like 'Bellman-Ford' cleanly
    clean = re.sub(r"\bbellman[\s-]+ford\b", " bellman_ford ", clean)
    clean = re.sub(r"\bdouble[\s-]+ended[\s-]+queue\b", " deque ", clean)
    clean = re.sub(r"\bunion[\s-]+find\b", " union_find ", clean)
    clean = re.sub(r"\bdisjoint[\s-]+set\b", " disjoint_set ", clean)
    clean = re.sub(r"\btopological\s+(?:sort(?:ing)?|order(?:ing)?)\b", " topological_sort ", clean)
    clean = re.sub(r"\bheap[\s-]?sort\b", " heapsort ", clean)
    clean = re.sub(r"\bmin[\s-]+heap\b", " min_heap ", clean)

    clean = re.sub(r"[^\w\s]", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def extract_semantic_tokens(
    text: str,
    extra_patterns: Optional[List[Tuple[re.Pattern[str], str]]] = None,
) -> List[str]:
    """Extracts ordered canonicalized tokens with safe stemming for retrieval and grounding."""
    canon = canonicalize_technical_text(text, extra_patterns=extra_patterns)
    if not canon:
        return []
    tokens: List[str] = []
    for raw in canon.split():
        tok = LEMMA_MAP.get(raw, raw)
        if tok in RETRIEVAL_STOPWORDS:
            continue
        if len(tok) == 1 and not tok.isdigit():
            continue
        tokens.append(tok)
    return tokens


def _match_corpus_phrases(
    tokens: List[str],
    phrase_map: Optional[Dict[Tuple[str, ...], str]] = None,
) -> List[str]:
    """Replaces matched multi-token corpus subject tuples in-order without touching BM25 tokens."""
    if not phrase_map or not tokens:
        return tokens
    out: List[str] = []
    i = 0
    n = len(tokens)
    while i < n:
        matched = False
        for span_len in (3, 2):
            if i + span_len <= n:
                key = tuple(tokens[i : i + span_len])
                if key in phrase_map:
                    out.append(phrase_map[key])
                    i += span_len
                    matched = True
                    break
        if not matched:
            out.append(tokens[i])
            i += 1
    return out


def extract_subjects(
    text: str,
    secondary_text: str = "",
    extra_entities: Optional[Set[str]] = None,
    extra_patterns: Optional[List[Tuple[re.Pattern[str], str]]] = None,
    phrase_map: Optional[Dict[Tuple[str, ...], str]] = None,
) -> Tuple[Optional[str], Set[str]]:
    """Identifies the primary grammatical subject concept and all subject entities present.

    Returns (primary_subject, all_subject_entities).
    When a sentence uses `<Subject> <verb> <Object>`, the earliest pre-verb entity
    is prioritized as primary_subject. Introductory prepositional/adverbial phrases before
    a comma (e.g. 'When given X, insertion sort runs...') are handled cleanly.
    """
    entity_vocab = PRIMARY_SUBJECT_ENTITIES | (extra_entities or set())

    primary_tokens = _match_corpus_phrases(extract_semantic_tokens(text), phrase_map)
    all_entities: Set[str] = {t for t in primary_tokens if t in entity_vocab}

    if secondary_text:
        sec_tokens = _match_corpus_phrases(extract_semantic_tokens(secondary_text), phrase_map)
        all_entities.update(t for t in sec_tokens if t in entity_vocab)

    def _find_pre_verb_subject(toks: List[str]) -> Optional[str]:
        pre_verb_entities: List[str] = []
        pre_verb_non_generic: List[str] = []
        for idx, tok in enumerate(toks):
            # Allow opening gerund operations ('Accessing an array...', 'Inserting an element...')
            # before the main verb, while breaking on other verbs at idx=0 (e.g. 'Pushing adds...')
            if tok in _RELATION_SPLIT_VERBS and not (idx == 0 and tok in {"access", "compute", "insert", "delete"}):
                break
            if tok in entity_vocab:
                pre_verb_entities.append(tok)
            elif tok not in _GENERIC_SUBJECT_PREFIX_TOKENS:
                pre_verb_non_generic.append(tok)
        if pre_verb_entities:
            non_generic = [e for e in pre_verb_entities if e not in {"array", "tree", "graph", "string"}]
            return non_generic[0] if non_generic else pre_verb_entities[0]
        if not pre_verb_non_generic:
            for tok in toks:
                if tok in entity_vocab:
                    return tok
        return None

    # When a sentence opens with an adverbial/prepositional modifier ('Without X, Y ...', 'When ..., Y ...'),
    # prioritize the main clause subject after the comma if one exists.
    primary_subject: Optional[str] = None
    if "," in text and re.match(r"^\s*(?:without|when|while|although|though|under|in|by|with)\b", text, re.IGNORECASE):
        after_comma = text.split(",", 1)[1].strip()
        if after_comma:
            after_toks = _match_corpus_phrases(extract_semantic_tokens(after_comma), phrase_map)
            primary_subject = _find_pre_verb_subject(after_toks)

    if primary_subject is None:
        primary_subject = _find_pre_verb_subject(primary_tokens)

    # Check post-comma main clause if sentence started with an adverbial/prepositional opener
    if primary_subject is None and "," in text:
        after_comma = text.split(",", 1)[1].strip()
        if after_comma:
            after_toks = _match_corpus_phrases(extract_semantic_tokens(after_comma), phrase_map)
            primary_subject = _find_pre_verb_subject(after_toks)

    if primary_subject is None and secondary_text:
        for tok in _match_corpus_phrases(extract_semantic_tokens(secondary_text), phrase_map):
            if tok in entity_vocab:
                primary_subject = tok
                break

    return primary_subject, all_entities


def _token_match_weight(query_tok: str, doc_token_set: Set[str]) -> float:
    """Returns 1.0 for exact canonical token match, 0.85 for safe semantic synonym, or 0.0."""
    if query_tok in doc_token_set:
        return 1.0
    syns = _SEMANTIC_SYNONYMS.get(query_tok)
    if syns and doc_token_set.intersection(syns):
        return 0.85
    return 0.0


@dataclass
class EvidenceRetrievalMatch:
    """Isolated diagnostic output of subject-aware evidence retrieval for a single record."""

    evidence: Dict[str, str]
    relevance_score: float
    bm25_score: float
    tfidf_score: float
    subject_alignment: float
    predicate_support: float
    topic_bonus: float
    claim_primary_subject: Optional[str]
    evidence_primary_subject: Optional[str]
    subject_mismatch: bool


class SubjectAwareEvidenceRetriever:
    """Lightweight offline CPU-only subject-aware BM25 + TF-IDF evidence retriever."""

    def __init__(
        self,
        evidence_records: Optional[List[Dict[str, str]]] = None,
        topics: Optional[Dict[str, Dict[str, str]]] = None,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.k1 = k1
        self.b = b
        self._custom_records = evidence_records is not None
        self._custom_topics = topics is not None
        self._topics = topics or {}
        self._source_signature: Optional[Tuple[object, ...]] = None

        if evidence_records is None:
            self._load_runtime_corpus()
        else:
            self._records = list(evidence_records)

        self._doc_entries: List[Dict[str, object]] = []
        self._idf: Dict[str, float] = {}
        self._bm25_idf: Dict[str, float] = {}
        self._avgdl: float = 1.0
        self._oov_bm25_idf: float = 1.0
        self._oov_tfidf_idf: float = 1.0
        self._corpus_entities: Set[str] = set()
        self._corpus_phrase_map: Dict[Tuple[str, ...], str] = {}
        self._dynamic_concept_patterns: List[Tuple[re.Pattern[str], str]] = []

        self._build_index()

    def _compute_runtime_signature(self) -> Tuple[object, ...]:
        import os
        from backend.db.config import get_datasets_dir

        base = get_datasets_dir()
        ev_stat = None
        for name in ("evidence.csv", "reference_evidence.csv"):
            p = base / name
            if p.exists():
                st = os.stat(p)
                ev_stat = (name, st.st_mtime_ns, st.st_size)
                break
        return (str(base), ev_stat)

    def _load_runtime_corpus(self) -> None:
        from backend.utils.dataset_loader import get_all_evidence, get_all_topics

        self._records = get_all_evidence()
        if not self._custom_topics:
            self._topics = get_all_topics()
        self._source_signature = self._compute_runtime_signature()

    def _ensure_corpus_current(self) -> None:
        if self._custom_records:
            return
        sig = self._compute_runtime_signature()
        if sig != self._source_signature:
            self._load_runtime_corpus()
            self._build_index()

    def _discover_corpus_entities(self) -> None:
        """Discovers domain subjects from corpus claim headers cleanly via token tuples."""
        phrase_map: Dict[Tuple[str, ...], str] = {}
        entities: Set[str] = set()

        for ev in self._records:
            # Focus discovery on record's primary claim statement to avoid picking up object-noun distractors
            claim_txt = ev.get("claim", "")
            ev_txt = ev.get("evidence_text", "")
            for src in (claim_txt, ev_txt):
                toks = extract_semantic_tokens(src)
                for tok in toks:
                    if tok in _STANDALONE_DOMAIN_SUBJECTS or tok in {
                        "bellman_ford", "topological_sort", "heapsort", "min_heap",
                        "union_find", "disjoint_set",
                    }:
                        entities.add(tok)
                # Discover 2-token `<Modifier> <HeadNoun>` technical names from claim headers
                if src == claim_txt:
                    for i in range(len(toks) - 1):
                        t0, t1 = toks[i], toks[i + 1]
                        is_allowed_modifier = (t0 not in _RELATION_SPLIT_VERBS) or (t0 == "insert" and t1 == "sort")
                        if (
                            t1 in _SUBJECT_HEAD_NOUNS
                            and is_allowed_modifier
                            and not (t1 == "algorithm" and t0 in _STANDALONE_DOMAIN_SUBJECTS)
                            and t0 not in _ADJECTIVE_PREFIX_SKIP
                            and t0 not in _GENERIC_SUBJECT_PREFIX_TOKENS
                            and t0 != "collision"
                            and "_" not in t0
                            and "_" not in t1
                        ):
                            slug = f"{t0}_{t1}"
                            if slug not in PRIMARY_SUBJECT_ENTITIES and slug != "hash_table":
                                phrase_map[(t0, t1)] = slug
                                entities.add(slug)

        self._corpus_phrase_map = phrase_map
        self._corpus_entities = entities
        self._dynamic_concept_patterns = []

    def canonicalize(self, text: str) -> str:
        """Canonicalizes text deterministically."""
        return canonicalize_technical_text(text)

    def extract_corpus_subjects(self, text: str, secondary_text: str = "") -> Tuple[Optional[str], Set[str]]:
        """Extracts primary and all subjects grounded in this retriever's corpus vocabulary."""
        return extract_subjects(
            text,
            secondary_text=secondary_text,
            extra_entities=self._corpus_entities,
            phrase_map=self._corpus_phrase_map,
        )

    def _build_index(self) -> None:
        """Pre-computes corpus BM25 and TF-IDF statistics deterministically."""
        self._doc_entries = []
        self._corpus_entities = set()
        self._corpus_phrase_map = {}
        self._dynamic_concept_patterns = []
        n_docs = len(self._records)
        if n_docs == 0:
            self._avgdl = 1.0
            return

        self._discover_corpus_entities()

        df_counts: Counter[str] = Counter()
        total_len = 0

        for ev in self._records:
            ev_claim = ev.get("claim", "")
            ev_text = ev.get("evidence_text", "")
            claim_tokens = extract_semantic_tokens(ev_claim)
            text_tokens = extract_semantic_tokens(ev_text)
            combined_tokens = claim_tokens + text_tokens

            ev_primary, ev_entities = self.extract_corpus_subjects(ev_claim, ev_text)

            tf_comb = Counter(combined_tokens)
            tf_claim = Counter(claim_tokens)
            tf_text = Counter(text_tokens)

            unique_terms = set(combined_tokens)
            for term in unique_terms:
                df_counts[term] += 1

            dl = max(1, len(combined_tokens))
            total_len += dl

            self._doc_entries.append({
                "evidence": ev,
                "claim_tokens": claim_tokens,
                "text_tokens": text_tokens,
                "combined_tokens": combined_tokens,
                "token_set": unique_terms,
                "tf_combined": tf_comb,
                "tf_claim": tf_claim,
                "tf_text": tf_text,
                "dl": dl,
                "dl_claim": max(1, len(claim_tokens)),
                "dl_text": max(1, len(text_tokens)),
                "ev_primary": ev_primary,
                "ev_entities": ev_entities,
            })

        self._avgdl = max(1.0, total_len / n_docs)

        # Standard smooth IDF and positive Robertson-Sparck-Jones BM25 IDF
        self._idf = {
            term: math.log((1.0 + n_docs) / (1.0 + df)) + 1.0
            for term, df in df_counts.items()
        }
        self._bm25_idf = {
            term: math.log(((n_docs - df + 0.5) / (df + 0.5)) + 1.0)
            for term, df in df_counts.items()
        }
        self._oov_tfidf_idf = math.log((1.0 + n_docs) / 1.0) + 1.0
        self._oov_bm25_idf = math.log(((n_docs + 0.5) / 0.5) + 1.0)

    def _compute_bm25_norm(
        self,
        q_tokens: List[str],
        doc_tf: Counter[str],
        doc_token_set: Set[str],
        doc_len: int,
        avg_len: float,
    ) -> float:
        """Computes query-normalized BM25 in [0.0, 1.0] where OOV query terms dilute score."""
        if not q_tokens or doc_len <= 0:
            return 0.0

        q_unique = list(dict.fromkeys(q_tokens))
        raw_score = 0.0
        ideal_score = 0.0
        norm_len = 1.0 - self.b + self.b * (doc_len / max(1.0, avg_len))

        for term in q_unique:
            idf = self._bm25_idf.get(term, self._oov_bm25_idf)
            ideal_score += idf * (self.k1 + 1.0) / (1.0 + self.k1)

            match_w = _token_match_weight(term, doc_token_set)
            if match_w > 0.0:
                tf = doc_tf.get(term, 0)
                if tf == 0:
                    # Matched via safe semantic synonym Cluster
                    syns = _SEMANTIC_SYNONYMS.get(term, set())
                    tf = max((doc_tf.get(s, 0) for s in syns), default=0)
                eff_tf = tf * match_w
                raw_score += idf * (eff_tf * (self.k1 + 1.0)) / (eff_tf + self.k1 * norm_len)

        if ideal_score <= 0.0:
            return 0.0
        return min(1.0, round(raw_score / ideal_score, 4))

    def _compute_tfidf_cosine(
        self,
        q_tokens: List[str],
        doc_tf: Counter[str],
        doc_token_set: Set[str],
    ) -> float:
        """Computes L2-normalized TF-IDF cosine similarity [0.0, 1.0] including OOV query norm."""
        if not q_tokens or not doc_tf:
            return 0.0

        q_counts = Counter(q_tokens)
        q_vec: Dict[str, float] = {}
        q_sq = 0.0
        for term, cnt in q_counts.items():
            idf = self._idf.get(term, self._oov_tfidf_idf)
            w = (1.0 + math.log(cnt)) * idf
            q_vec[term] = w
            q_sq += w * w

        d_vec: Dict[str, float] = {}
        d_sq = 0.0
        for term, cnt in doc_tf.items():
            idf = self._idf.get(term, self._oov_tfidf_idf)
            w = (1.0 + math.log(cnt)) * idf
            d_vec[term] = w
            d_sq += w * w

        if q_sq <= 0.0 or d_sq <= 0.0:
            return 0.0

        dot = 0.0
        for term, q_w in q_vec.items():
            if term in d_vec:
                dot += q_w * d_vec[term]
            else:
                syns = _SEMANTIC_SYNONYMS.get(term)
                if syns:
                    matched_syn = max((d_vec[s] for s in syns if s in d_vec), default=0.0)
                    dot += 0.85 * q_w * matched_syn

        return min(1.0, max(0.0, round(dot / (math.sqrt(q_sq) * math.sqrt(d_sq)), 4)))

    @staticmethod
    def _compute_subject_alignment(
        claim_primary: Optional[str],
        claim_entities: Set[str],
        ev_primary: Optional[str],
        ev_entities: Set[str],
    ) -> Tuple[float, float, bool]:
        """Evaluates subject/entity alignment and detects cross-subject keyword traps.

        Returns (subject_alignment, multiplier, subject_mismatch).
        """
        if claim_primary is None:
            return 0.50, 1.0, False

        if ev_primary == claim_primary:
            return 1.0, 1.0, False

        if claim_primary in ev_entities:
            # Specialized child evidence when claim asks only for parent concept (e.g. priority_queue vs queue)
            if ev_primary and SPECIALIZED_PARENT_MAP.get(ev_primary) == claim_primary:
                if ev_primary in claim_entities:
                    return 0.85, 0.95, False
                return 0.45, 0.72, False
            # Secondary match only valid if evidence's own primary subject is also mentioned or generic
            if ev_primary is None or ev_primary in claim_entities:
                return 0.70, 0.90, False
            # Evidence primary entity is an unmentioned unrelated algorithm/concept mentioning claim_primary only incidentally
            return 0.15, 0.25, True

        # Specialized variant entity vs parent concept (e.g. red_black_tree vs binary_search_tree)
        parent = SPECIALIZED_PARENT_MAP.get(claim_primary)
        if parent and parent in ev_entities:
            return 0.35, 0.70, False

        if ev_primary and ev_primary != claim_primary:
            return 0.0, 0.20, True

        return 0.30, 0.50, False

    def _compute_predicate_support(
        self,
        q_tokens: List[str],
        claim_entities: Set[str],
        doc_token_set: Set[str],
        has_ungrounded_modifier: bool,
        claim_primary: Optional[str] = None,
    ) -> float:
        """Measures fraction of non-subject claim predicates grounded in evidence (IDF-weighted)."""
        # Keep specialized variant modifiers as predicates that MUST be grounded
        entity_vocab = PRIMARY_SUBJECT_ENTITIES | self._corpus_entities
        predicate_terms: List[str] = []
        seen: Set[str] = set()
        for tok in q_tokens:
            if tok in seen or tok in PREDICATE_FILLER_TOKENS:
                continue
            if tok == claim_primary or (
                tok in entity_vocab and tok in claim_entities and tok not in {"array", "tree", "graph"}
            ):
                continue
            seen.add(tok)
            predicate_terms.append(tok)

        if not predicate_terms:
            # Pure identity assertion about a canonical entity (e.g. 'DFS' only)
            return 0.0 if has_ungrounded_modifier else 1.0

        total_weight = 0.0
        matched_weight = 0.0
        for tok in predicate_terms:
            weight = self._idf.get(tok, self._oov_tfidf_idf)
            total_weight += weight
            match_w = _token_match_weight(tok, doc_token_set)
            matched_weight += weight * match_w

        if total_weight <= 0.0:
            return 0.0
        score = matched_weight / total_weight
        if has_ungrounded_modifier:
            score *= 0.65
        return min(1.0, round(score, 4))

    def _score_entry(
        self,
        claim: str,
        entry: Dict[str, object],
        topic_id: Optional[str] = None,
    ) -> EvidenceRetrievalMatch:
        q_tokens = extract_semantic_tokens(claim, extra_patterns=self._dynamic_concept_patterns)
        claim_primary, claim_entities = self.extract_corpus_subjects(claim)

        ev: Dict[str, str] = entry["evidence"]  # type: ignore[assignment]
        ev_primary: Optional[str] = entry["ev_primary"]  # type: ignore[assignment]
        ev_entities: Set[str] = entry["ev_entities"]  # type: ignore[assignment]
        doc_token_set: Set[str] = entry["token_set"]  # type: ignore[assignment]
        tf_claim: Counter[str] = entry["tf_claim"]  # type: ignore[assignment]
        tf_text: Counter[str] = entry["tf_text"]  # type: ignore[assignment]
        tf_comb: Counter[str] = entry["tf_combined"]  # type: ignore[assignment]
        dl: int = entry["dl"]  # type: ignore[assignment]
        dl_claim: int = entry["dl_claim"]  # type: ignore[assignment]
        dl_text: int = entry["dl_text"]  # type: ignore[assignment]

        avg_claim_dl = max(1.0, self._avgdl * 0.35)
        avg_text_dl = max(1.0, self._avgdl * 0.65)

        bm25_comb = self._compute_bm25_norm(q_tokens, tf_comb, doc_token_set, dl, self._avgdl)
        bm25_claim = self._compute_bm25_norm(q_tokens, tf_claim, set(tf_claim.keys()), dl_claim, avg_claim_dl)
        bm25_text = self._compute_bm25_norm(q_tokens, tf_text, set(tf_text.keys()), dl_text, avg_text_dl)
        bm25_score = max(bm25_comb, bm25_claim, bm25_text)

        tfidf_comb = self._compute_tfidf_cosine(q_tokens, tf_comb, doc_token_set)
        tfidf_claim = self._compute_tfidf_cosine(q_tokens, tf_claim, set(tf_claim.keys()))
        tfidf_text = self._compute_tfidf_cosine(q_tokens, tf_text, set(tf_text.keys()))
        tfidf_score = max(tfidf_comb, tfidf_claim, tfidf_text)

        subject_alignment, subject_mult, subject_mismatch = self._compute_subject_alignment(
            claim_primary=claim_primary,
            claim_entities=claim_entities,
            ev_primary=ev_primary,
            ev_entities=ev_entities,
        )

        # Detect specialized sub-type modifiers attached to a general entity (e.g. 'tail_call', 'red_black_tree')
        has_ungrounded_modifier = bool(
            claim_primary
            and claim_primary not in doc_token_set
            and SPECIALIZED_PARENT_MAP.get(claim_primary) is not None
        )

        predicate_support = self._compute_predicate_support(
            q_tokens=q_tokens,
            claim_entities=claim_entities,
            doc_token_set=doc_token_set,
            has_ungrounded_modifier=has_ungrounded_modifier,
            claim_primary=claim_primary,
        )

        # Combine BM25 + TF-IDF + Subject Alignment without letting bare-noun matches
        # bypass lexical/predicate evidence thresholds
        lexical_signal = (0.55 * bm25_score) + (0.45 * tfidf_score)
        subject_gate = min(1.0, (lexical_signal / 0.28) + (0.5 * predicate_support))
        subject_contribution = 0.25 * subject_alignment * subject_gate
        base_score = (0.42 * bm25_score) + (0.33 * tfidf_score) + subject_contribution
        base_score *= subject_mult

        topic_bonus = 0.0
        if (
            topic_id
            and topic_id.strip()
            and topic_id.strip() == ev.get("topic_id", "")
            and not subject_mismatch
            and (bm25_score > 0.0 or tfidf_score > 0.0)
        ):
            topic_bonus = 0.12

        final_relevance = min(1.0, round(base_score + topic_bonus, 4))

        return EvidenceRetrievalMatch(
            evidence=ev,
            relevance_score=final_relevance,
            bm25_score=bm25_score,
            tfidf_score=tfidf_score,
            subject_alignment=subject_alignment,
            predicate_support=predicate_support,
            topic_bonus=topic_bonus,
            claim_primary_subject=claim_primary,
            evidence_primary_subject=ev_primary,
            subject_mismatch=subject_mismatch,
        )

    def score_pair(
        self,
        claim: str,
        evidence_record: Dict[str, str],
        topic_id: Optional[str] = None,
    ) -> EvidenceRetrievalMatch:
        """Scores a single claim against an arbitrary evidence record using corpus IDF statistics."""
        ev_claim = evidence_record.get("claim", "")
        ev_text = evidence_record.get("evidence_text", "")
        claim_tokens = extract_semantic_tokens(ev_claim, extra_patterns=self._dynamic_concept_patterns)
        text_tokens = extract_semantic_tokens(ev_text, extra_patterns=self._dynamic_concept_patterns)
        combined_tokens = claim_tokens + text_tokens
        ev_primary, ev_entities = self.extract_corpus_subjects(ev_claim, ev_text)

        entry: Dict[str, object] = {
            "evidence": evidence_record,
            "claim_tokens": claim_tokens,
            "text_tokens": text_tokens,
            "combined_tokens": combined_tokens,
            "token_set": set(combined_tokens),
            "tf_combined": Counter(combined_tokens),
            "tf_claim": Counter(claim_tokens),
            "tf_text": Counter(text_tokens),
            "dl": max(1, len(combined_tokens)),
            "dl_claim": max(1, len(claim_tokens)),
            "dl_text": max(1, len(text_tokens)),
            "ev_primary": ev_primary,
            "ev_entities": ev_entities,
        }
        return self._score_entry(claim=claim, entry=entry, topic_id=topic_id)

    def retrieve(
        self,
        claim: str,
        topic_id: Optional[str] = None,
        top_k: int = 5,
        min_relevance: float = 0.15,
    ) -> List[EvidenceRetrievalMatch]:
        """Retrieves and ranks top_k evidence matches by subject-aware relevance descending."""
        self._ensure_corpus_current()
        if not claim or not claim.strip() or not self._doc_entries or top_k < 1:
            return []

        claim_clean = claim.strip()
        scored = [self._score_entry(claim_clean, entry, topic_id=topic_id) for entry in self._doc_entries]
        filtered = [m for m in scored if m.relevance_score >= min_relevance]

        # When any matched-subject record meets threshold, exclude disjoint wrong-subject distractors
        if any(not m.subject_mismatch for m in filtered):
            filtered = [m for m in filtered if not m.subject_mismatch]

        filtered.sort(
            key=lambda m: (
                -m.relevance_score,
                -m.subject_alignment,
                -m.predicate_support,
                str(m.evidence.get("evidence_id", "")),
            )
        )
        return filtered[:top_k]

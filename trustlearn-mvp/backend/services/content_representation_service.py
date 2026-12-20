"""Local TF-IDF Content Representation / Embedding Layer Service (PS-4).

Provides CPU-compatible, deterministic vector representation and cosine similarity 
scoring for learning content items without external APIs or cloud LLMs.
"""

import math
import os
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Set, Tuple
from backend.db.config import get_db_path
from backend.db.repositories import list_content
from backend.db.seed import ensure_database_seeded

# Standard English Stopwords for text vectorization
STOPWORDS: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any",
    "are", "aren't", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "can't", "cannot", "could", "did", "do",
    "does", "doing", "down", "during", "each", "few", "for", "from", "further", "had",
    "has", "have", "having", "he", "her", "here", "hers", "herself", "him", "himself",
    "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me",
    "more", "most", "my", "myself", "no", "nor", "not", "of", "off", "on", "once",
    "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own", "same",
    "she", "should", "so", "some", "such", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when",
    "where", "which", "while", "who", "whom", "why", "with", "would", "you", "your"
}


def tokenize(text: str) -> List[str]:
    """Tokenizes normalized text into lowercased alphanumeric tokens excluding stopwords."""
    if not text:
        return []
    clean_text = text.lower().strip()
    words = re.findall(r"\b[a-z0-9]+\b", clean_text)
    return [w for w in words if w not in STOPWORDS and len(w) > 1]


class ContentRepresentationService:
    """Service providing local TF-IDF vector representations and cosine similarity calculation."""

    _instance: Optional["ContentRepresentationService"] = None

    def __init__(self) -> None:
        self.vocabulary: List[str] = []
        self.term_to_index: Dict[str, int] = {}
        self.idf: Dict[str, float] = {}
        self.content_vectors: Dict[str, Dict[str, float]] = {}  # content_id -> term weights
        self.content_vector_norms: Dict[str, float] = {}       # content_id -> L2 norm
        self.content_catalog: Dict[str, Dict[str, Any]] = {}
        self.is_indexed: bool = False
        self._index_signature: Optional[Tuple[Any, ...]] = None

        self.build_index()

    def _fast_db_signature(self) -> Tuple[str, int, int]:
        db_p = get_db_path().resolve()
        try:
            st = os.stat(db_p)
            wal_p = db_p.parent / f"{db_p.name}-wal"
            wal_mtime = os.stat(wal_p).st_mtime_ns if wal_p.exists() else 0
            return (str(db_p), st.st_mtime_ns ^ wal_mtime, st.st_size)
        except OSError:
            return (str(db_p), 0, 0)

    def _fetch_sqlite_contents(self) -> Tuple[Tuple[Any, ...], List[Dict[str, Any]]]:
        ensure_database_seeded()
        _, raw_contents = list_content(limit=None, offset=0)
        db_key = str(get_db_path().resolve())
        sig = (
            db_key,
            tuple(
                (
                    str(c.get("content_id") or ""),
                    str(c.get("title") or ""),
                    str(c.get("description") or ""),
                    str(c.get("learning_objective") or ""),
                )
                for c in raw_contents
            ),
        )
        return sig, raw_contents

    def _ensure_index_current(self) -> None:
        """Rebuild the TF-IDF index only if the active DB file or catalogue changed."""
        fast_sig = self._fast_db_signature()
        if self.is_indexed and fast_sig == getattr(self, "_fast_sig", None):
            return
        sig, raw_contents = self._fetch_sqlite_contents()
        self._fast_sig = self._fast_db_signature()
        if not self.is_indexed or sig != self._index_signature:
            self.build_index(preloaded=(sig, raw_contents))

    def build_index(
        self,
        preloaded: Optional[Tuple[Tuple[Any, ...], List[Dict[str, Any]]]] = None,
    ) -> None:
        """Builds TF-IDF vocabulary and document vectors from the active SQLite learning_content table."""
        sig, raw_contents = preloaded if preloaded is not None else self._fetch_sqlite_contents()
        self.content_catalog = {str(c["content_id"]): c for c in raw_contents if c.get("content_id")}

        # Step 1: Collect combined text per document
        doc_tokens: Dict[str, List[str]] = {}
        doc_freqs: Counter = Counter()
        N = len(raw_contents)

        for content in raw_contents:
            c_id = str(content.get("content_id") or "")
            if not c_id:
                continue
            # Combine semantically meaningful text fields: title, description, learning_objective
            combined_text = " ".join([
                str(content.get("title") or ""),
                str(content.get("description") or ""),
                str(content.get("learning_objective") or ""),
            ])
            tokens = tokenize(combined_text)
            doc_tokens[c_id] = tokens
            
            # Count unique terms per document for IDF
            unique_terms = set(tokens)
            for term in unique_terms:
                doc_freqs[term] += 1

        # Step 2: Compute Smooth IDF: idf(t) = log((1 + N) / (1 + df(t))) + 1
        self.vocabulary = sorted(list(doc_freqs.keys()))
        self.term_to_index = {term: idx for idx, term in enumerate(self.vocabulary)}
        
        self.idf = {
            term: math.log((1.0 + N) / (1.0 + df)) + 1.0
            for term, df in doc_freqs.items()
        }

        # Step 3: Calculate TF-IDF vectors per document
        self.content_vectors = {}
        self.content_vector_norms = {}

        for c_id, tokens in doc_tokens.items():
            if not tokens:
                self.content_vectors[c_id] = {}
                self.content_vector_norms[c_id] = 0.0
                continue

            tf_counter = Counter(tokens)
            total_tokens = len(tokens)
            
            # Compute TF-IDF weights: (tf / total_tokens) * idf
            vector: Dict[str, float] = {}
            squared_sum = 0.0

            for term, count in tf_counter.items():
                tf = count / total_tokens
                tfidf_val = tf * self.idf[term]
                vector[term] = tfidf_val
                squared_sum += tfidf_val ** 2

            self.content_vectors[c_id] = vector
            self.content_vector_norms[c_id] = math.sqrt(squared_sum) if squared_sum > 0 else 0.0

        self.is_indexed = True
        self._index_signature = sig
        self._fast_sig = self._fast_db_signature()

    def get_vector(self, content_id: str) -> Dict[str, float]:
        """Retrieves sparse TF-IDF vector weights for a content item."""
        self._ensure_index_current()
        return self.content_vectors.get(content_id, {})

    def get_text_vector(self, text: str) -> Tuple[Dict[str, float], float]:
        """Computes TF-IDF vector and L2 norm for an arbitrary query text string."""
        self._ensure_index_current()
        tokens = tokenize(text)
        if not tokens:
            return {}, 0.0

        tf_counter = Counter(tokens)
        total_tokens = len(tokens)
        
        vector: Dict[str, float] = {}
        squared_sum = 0.0

        for term, count in tf_counter.items():
            if term in self.idf:
                tf = count / total_tokens
                tfidf_val = tf * self.idf[term]
                vector[term] = tfidf_val
                squared_sum += tfidf_val ** 2

        norm = math.sqrt(squared_sum) if squared_sum > 0 else 0.0
        return vector, norm

    def similarity(self, query_text: str, content_id: str) -> float:
        """Calculates cosine similarity [0.0 - 1.0] between a query text and a content item."""
        self._ensure_index_current()
        if not query_text or not query_text.strip():
            return 0.0

        if content_id not in self.content_vectors:
            return 0.0

        q_vec, q_norm = self.get_text_vector(query_text)
        c_vec = self.content_vectors[content_id]
        c_norm = self.content_vector_norms[content_id]

        if q_norm == 0.0 or c_norm == 0.0:
            return 0.0

        # Dot product over intersecting terms
        dot_product = 0.0
        for term, q_val in q_vec.items():
            if term in c_vec:
                dot_product += q_val * c_vec[term]

        cosine_sim = dot_product / (q_norm * c_norm)
        return min(1.0, max(0.0, round(cosine_sim, 4)))

    def rank_by_similarity(self, query_text: str, top_k: Optional[int] = None) -> List[Tuple[str, float]]:
        """Ranks all indexed content items by cosine similarity to query text."""
        self._ensure_index_current()
        scores: List[Tuple[str, float]] = []
        for c_id in self.content_catalog:
            sim = self.similarity(query_text, c_id)
            scores.append((c_id, sim))

        scores.sort(key=lambda x: (-x[1], x[0]))
        if top_k is not None and top_k > 0:
            return scores[:top_k]
        return scores

    def get_representation_explainability(self, query_text: str, content_id: str) -> Dict[str, Any]:
        """Provides transparent factor details explaining TF-IDF similarity match."""
        sim = self.similarity(query_text, content_id)
        q_vec, _ = self.get_text_vector(query_text)
        c_vec = self.content_vectors.get(content_id, {})
        
        matched_terms = [t for t in q_vec if t in c_vec]
        content_info = self.content_catalog.get(content_id, {})

        return {
            "content_id": content_id,
            "title": content_info.get("title", ""),
            "cosine_similarity": sim,
            "matched_terms": sorted(matched_terms),
            "matched_terms_count": len(matched_terms)
        }

"""Unit tests for ContentRepresentationService (TF-IDF Cosine Similarity Layer)."""

import pytest
from backend.services.content_representation_service import ContentRepresentationService, tokenize


class TestContentRepresentationService:
    """Test suite evaluating local CPU TF-IDF vector representation and cosine similarity."""

    def setup_method(self) -> None:
        self.service = ContentRepresentationService()

    def test_build_index_success(self) -> None:
        """Verify TF-IDF index builds successfully over learning_content.csv."""
        assert self.service.is_indexed is True
        assert len(self.service.vocabulary) > 50
        assert len(self.service.content_vectors) == 50
        assert len(self.service.content_vector_norms) == 50

    def test_all_valid_contents_have_vectors(self) -> None:
        """Verify all valid content items receive TF-IDF sparse vectors."""
        for c_id, vec in self.service.content_vectors.items():
            assert isinstance(vec, dict)
            assert self.service.content_vector_norms[c_id] >= 0.0

    def test_similar_content_high_similarity(self) -> None:
        """Verify relevant query produces high cosine similarity with target content."""
        query = "Python lists and contiguous arrays indexing operations"
        sim_array = self.service.similarity(query, "CNT_001")
        assert sim_array > 0.15

    def test_unrelated_content_low_similarity(self) -> None:
        """Verify unrelated query text produces low or zero similarity."""
        query = "Dynamic programming memoization grid paths"
        sim_array = self.service.similarity(query, "CNT_001")  # CNT_001 is about Arrays
        sim_dp = self.service.similarity(query, "CNT_008")     # CNT_008 is about DP
        assert sim_dp > sim_array

    def test_deterministic_output(self) -> None:
        """Verify similarity calculations are strictly deterministic across multiple calls."""
        query = "Binary search logarithmic time complexity"
        sim_1 = self.service.similarity(query, "CNT_004")
        sim_2 = self.service.similarity(query, "CNT_004")
        assert sim_1 == sim_2

    def test_unknown_content_id_handled_safely(self) -> None:
        """Verify requesting vector or similarity for unknown content_id returns empty/zero safely."""
        vec = self.service.get_vector("CNT_INVALID_999")
        assert vec == {}

        sim = self.similarity_safe("Binary search", "CNT_INVALID_999")
        assert sim == 0.0

    def similarity_safe(self, query: str, content_id: str) -> float:
        return self.service.similarity(query, content_id)

    def test_rank_by_similarity(self) -> None:
        """Verify ranking all items by similarity to a search topic."""
        ranked = self.service.rank_by_similarity("Stack LIFO data structure push pop", top_k=5)
        assert len(ranked) == 5
        top_c_id, top_score = ranked[0]
        assert top_score > 0.0
        assert top_c_id.startswith("CNT_")

    def test_representation_explainability(self) -> None:
        """Verify transparent explainability details for TF-IDF matches."""
        info = self.service.get_representation_explainability("stack lifo operation", "CNT_002")
        assert info["content_id"] == "CNT_002"
        assert "cosine_similarity" in info
        assert "matched_terms" in info
        assert isinstance(info["matched_terms"], list)

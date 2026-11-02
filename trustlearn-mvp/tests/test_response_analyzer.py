"""Unit tests for ResponseAnalyzer service."""

import pytest
from backend.services.response_analyzer import ResponseAnalyzer


class TestResponseAnalyzer:
    """Test suite evaluating ResponseAnalyzer sentence/claim span extraction and offset calculation."""

    def setup_method(self) -> None:
        self.analyzer = ResponseAnalyzer()

    def test_empty_response_raises_exception(self) -> None:
        """Verify empty or whitespace response_text raises ValueError."""
        with pytest.raises(ValueError):
            self.analyzer.extract_claim_spans("")

        with pytest.raises(ValueError):
            self.analyzer.extract_claim_spans("   ")

    def test_single_sentence_extraction(self) -> None:
        """Verify single sentence extraction with exact offsets."""
        text = "A stack operates on a Last-In-First-Out (LIFO) order."
        spans = self.analyzer.extract_claim_spans(text)
        
        assert len(spans) == 1
        assert spans[0].text == text
        assert spans[0].start == 0
        assert spans[0].end == len(text)
        assert spans[0].unit_type == "factual_statement"

    def test_multiple_sentence_offsets(self) -> None:
        """Verify multi-sentence response text produces accurate character offsets."""
        text = "A stack follows LIFO. A queue follows FIFO protocol."
        spans = self.analyzer.extract_claim_spans(text)

        assert len(spans) == 2
        assert spans[0].text == "A stack follows LIFO."
        assert text[spans[0].start:spans[0].end] == "A stack follows LIFO."
        
        assert spans[1].text == "A queue follows FIFO protocol."
        assert text[spans[1].start:spans[1].end] == "A queue follows FIFO protocol."

    def test_unit_type_classification(self) -> None:
        """Verify basic sentence unit classification."""
        text = "In my opinion, arrays are best. Assuming O(1) access, stacks work."
        spans = self.analyzer.extract_claim_spans(text)

        assert len(spans) == 2
        assert spans[0].unit_type == "opinion"
        assert spans[1].unit_type == "assumption_inference"

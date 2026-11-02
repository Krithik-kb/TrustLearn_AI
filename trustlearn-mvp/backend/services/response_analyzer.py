"""Lightweight Response Analyzer Service for PS-2.

Splits AI-generated response text into sentence/claim spans with stable character offsets,
classifying basic statement types for deterministic verification processing.
"""

import re
from typing import Any, Dict, List, Optional


class ExtractedSpan:
    """Dataclass holding extracted claim span metadata and offsets."""

    def __init__(self, text: str, start: int, end: int, unit_type: str = "factual_statement") -> None:
        self.text = text
        self.start = start
        self.end = end
        self.unit_type = unit_type

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "start": self.start,
            "end": self.end,
            "unit_type": self.unit_type
        }


class ResponseAnalyzer:
    """Lightweight deterministic NLP analyzer splitting text into claim units with offsets."""

    def extract_claim_spans(self, response_text: str) -> List[ExtractedSpan]:
        """Splits response text into sentence/claim units with exact character offsets."""
        if not response_text or not response_text.strip():
            raise ValueError("response_text must not be empty.")

        spans: List[ExtractedSpan] = []

        # Split response into sentence segments while keeping track of character offsets
        pattern = re.compile(r"([^.!?\n]+[.!?\n]*)", re.MULTILINE)

        for match in pattern.finditer(response_text):
            raw_segment = match.group(1)
            start_offset = match.start()

            # Trim leading/trailing whitespace while computing exact text offsets
            stripped = raw_segment.strip()
            if not stripped or len(stripped) < 3:
                continue

            rel_start = start_offset + raw_segment.find(stripped)
            rel_end = rel_start + len(stripped)

            unit_type = self._classify_unit_type(stripped)

            spans.append(
                ExtractedSpan(
                    text=stripped,
                    start=rel_start,
                    end=rel_end,
                    unit_type=unit_type
                )
            )

        # Fallback if text does not contain explicit punctuation boundaries
        if not spans and response_text.strip():
            raw_stripped = response_text.strip()
            rel_start = response_text.find(raw_stripped)
            rel_end = rel_start + len(raw_stripped)
            spans.append(
                ExtractedSpan(
                    text=raw_stripped,
                    start=rel_start,
                    end=rel_end,
                    unit_type=self._classify_unit_type(raw_stripped)
                )
            )

        return spans

    def _classify_unit_type(self, sentence: str) -> str:
        """Classifies sentence unit into factual_statement, opinion, assumption_inference, or unsupported_general."""
        text_lower = sentence.lower()

        # Opinion indicators
        opinion_cues = ["i think", "in my opinion", "arguably", "best", "worst", "feeling", "prefer", "personally"]
        if any(cue in text_lower for cue in opinion_cues):
            return "opinion"

        # Assumption/inference indicators
        assumption_cues = ["assuming", "suppose", "might be", "probably", "presumably", "could be", "it seems"]
        if any(cue in text_lower for cue in assumption_cues):
            return "assumption_inference"

        # General/meta indicators
        general_cues = ["hello", "hi there", "sure", "here is", "let me know", "hope this helps"]
        if any(cue in text_lower for cue in general_cues) and len(sentence.split()) <= 4:
            return "unsupported_general"

        return "factual_statement"

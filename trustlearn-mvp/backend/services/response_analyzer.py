"""Lightweight Response Analyzer Service for PS-2.

Splits AI-generated response text into sentence/claim spans with stable character offsets,
classifying basic statement types for deterministic verification processing.
"""

import re
from typing import Any, Dict, List, Optional, Tuple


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

        # Split response into sentence/semicolon claim segments while respecting decimals (3.14) and quoted spans ("...")
        in_quotes = False
        seg_start = 0
        n = len(response_text)
        raw_boundaries: List[Tuple[int, int]] = []

        i = 0
        while i < n:
            ch = response_text[i]
            if ch == '"':
                was_in_quotes = in_quotes
                in_quotes = not in_quotes
                if was_in_quotes and i > seg_start and response_text[i - 1] in {".", "!", "?"}:
                    raw_boundaries.append((seg_start, i + 1))
                    seg_start = i + 1
                    i += 1
                    continue
            elif not in_quotes:
                is_decimal_dot = (
                    ch == "."
                    and i > 0
                    and i + 1 < n
                    and response_text[i - 1].isdigit()
                    and response_text[i + 1].isdigit()
                )
                is_abbrev_dot = (
                    ch == "."
                    and i >= 2
                    and response_text[i - 2 : i + 1].lower() in {"e.g", "i.e", "dr.", "vs."}
                )
                if ch in {"!", "?", "\n", ";"} or (ch == "." and not is_decimal_dot and not is_abbrev_dot):
                    # Consume consecutive punctuation (e.g. '."', '!')
                    end_idx = i + 1
                    while end_idx < n and response_text[end_idx] in {".", "!", "?", '"'}:
                        if response_text[end_idx] == '"':
                            in_quotes = False
                        end_idx += 1
                    raw_boundaries.append((seg_start, end_idx))
                    seg_start = end_idx
                    i = end_idx
                    continue
            i += 1

        if seg_start < n:
            raw_boundaries.append((seg_start, n))

        for start_offset, end_offset in raw_boundaries:
            raw_segment = response_text[start_offset:end_offset]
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
        """Classifies sentence unit into factual_statement, opinion, assumption, generated_inference, or unsupported_general."""
        text_lower = sentence.lower()

        # Opinion indicators
        opinion_cues = ["i think", "in my opinion", "arguably", "feeling", "prefer", "personally"]
        if any(cue in text_lower for cue in opinion_cues):
            return "opinion"

        # Assumption/inference indicators
        assumption_cues = [
            "assuming",
            "suppose",
            "let us assume",
            "if we assume",
            "might be",
            "probably",
            "presumably",
            "could be",
            "it seems",
            "therefore",
            "thus,",
            "hence,",
            "consequently",
            "this implies",
            "it follows that",
        ]
        if any(cue in text_lower for cue in assumption_cues):
            return "assumption_inference"

        # General/meta indicators
        general_cues = ["hello", "hi there", "sure", "here is", "let me know", "hope this helps"]
        if any(cue in text_lower for cue in general_cues) and len(sentence.split()) <= 4:
            return "unsupported_general"

        return "factual_statement"


def map_unit_type_to_epistemic_label(unit_type: str, sentence: str = "") -> str:
    """Map internal ResponseAnalyzer unit_type to user-facing epistemic classification."""
    if unit_type == "opinion":
        return "OPINION"
    if unit_type == "unsupported_general":
        return "OPINION"
    if unit_type == "assumption_inference":
        text_lower = (sentence or "").lower()
        explicit_assumptions = ("assuming", "suppose", "let us assume", "if we assume", "presumably")
        if any(cue in text_lower for cue in explicit_assumptions):
            return "ASSUMPTION"
        return "GENERATED_INFERENCE"
    return "FACT"

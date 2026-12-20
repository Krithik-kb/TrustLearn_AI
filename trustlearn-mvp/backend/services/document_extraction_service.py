"""Safe offline document text extraction with page/section provenance for PS-2 verification."""

from dataclasses import dataclass
import io
from pathlib import Path
from typing import List, Optional

from docx import Document
from pypdf import PdfReader

MAX_DOCUMENT_BYTES = 5 * 1024 * 1024  # 5 MB safety limit
MAX_EXTRACTED_CHARS = 100_000
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentValidationError(Exception):
    """Raised when an uploaded file fails type, size, or emptiness validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class DocumentExtractionError(Exception):
    """Raised when a document is corrupt or contains no extractable text."""

    pass


@dataclass(frozen=True)
class DocumentSegment:
    """Extracted text segment with character offsets in the joined full_text."""

    location: str
    text: str
    start_offset: int
    end_offset: int


@dataclass(frozen=True)
class ExtractedDocument:
    """Structured extraction output preserving page/section provenance."""

    filename: str
    file_type: str
    full_text: str
    segments: List[DocumentSegment]
    extracted_characters: int
    total_segments: int


def _build_segments(raw_parts: List[tuple[str, str]]) -> ExtractedDocument | None:
    """Join non-empty (location, text) pairs with double newlines and compute exact offsets."""
    segments: List[DocumentSegment] = []
    chunks: List[str] = []
    cursor = 0
    for location, raw_text in raw_parts:
        cleaned = " ".join(raw_text.split()).strip()
        if not cleaned:
            continue
        if chunks:
            cursor += 2  # "\n\n" separator
        start = cursor
        end = start + len(cleaned)
        if end > MAX_EXTRACTED_CHARS:
            remaining = MAX_EXTRACTED_CHARS - start
            if remaining <= 0:
                break
            cleaned = cleaned[:remaining].rstrip()
            end = start + len(cleaned)
        chunks.append(cleaned)
        segments.append(
            DocumentSegment(
                location=location,
                text=cleaned,
                start_offset=start,
                end_offset=end,
            )
        )
        cursor = end
        if cursor >= MAX_EXTRACTED_CHARS:
            break

    if not chunks:
        return None
    full_text = "\n\n".join(chunks)
    return ExtractedDocument(
        filename="",
        file_type="",
        full_text=full_text,
        segments=segments,
        extracted_characters=len(full_text),
        total_segments=len(segments),
    )


def extract_document_text(filename: str, content: bytes) -> ExtractedDocument:
    """Validate and extract readable text + page/section provenance from PDF, DOCX, or TXT."""
    safe_name = Path(filename or "").name.strip()
    if not safe_name:
        raise DocumentValidationError("A valid filename is required.", status_code=400)

    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            f"Unsupported file type '{ext or 'unknown'}'. Allowed formats: .pdf, .docx, .txt.",
            status_code=415,
        )

    if not content:
        raise DocumentValidationError("Uploaded file is empty.", status_code=400)

    if len(content) > MAX_DOCUMENT_BYTES:
        raise DocumentValidationError(
            f"File exceeds maximum allowed size of {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB.",
            status_code=413,
        )

    raw_parts: List[tuple[str, str]] = []

    if ext == ".txt":
        try:
            decoded = content.decode("utf-8")
        except UnicodeDecodeError:
            decoded = content.decode("latin-1", errors="replace")
        paragraphs = [p.strip() for p in decoded.replace("\r\n", "\n").split("\n\n") if p.strip()]
        if not paragraphs and decoded.strip():
            paragraphs = [decoded.strip()]
        raw_parts = [(f"Section {idx + 1}", p) for idx, p in enumerate(paragraphs)]
        built = _build_segments(raw_parts)
        if built is None:
            raise DocumentExtractionError("The uploaded TXT file contains no readable text.")
        return ExtractedDocument(
            filename=safe_name,
            file_type="txt",
            full_text=built.full_text,
            segments=built.segments,
            extracted_characters=built.extracted_characters,
            total_segments=built.total_segments,
        )

    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            for idx, page in enumerate(reader.pages):
                page_text = page.extract_text() or ""
                if page_text.strip():
                    raw_parts.append((f"Page {idx + 1}", page_text))
        except Exception as exc:
            raise DocumentExtractionError(f"Unable to parse PDF file: {exc}") from exc

        built = _build_segments(raw_parts)
        if built is None:
            raise DocumentExtractionError(
                "No selectable text could be extracted from this PDF. "
                "Scanned/image-only PDF OCR is documented as a separate future extension."
            )
        return ExtractedDocument(
            filename=safe_name,
            file_type="pdf",
            full_text=built.full_text,
            segments=built.segments,
            extracted_characters=built.extracted_characters,
            total_segments=built.total_segments,
        )

    # .docx
    try:
        doc = Document(io.BytesIO(content))
        section_idx = 0
        for para in doc.paragraphs:
            if para.text and para.text.strip():
                section_idx += 1
                raw_parts.append((f"Section {section_idx}", para.text))
        for table in doc.tables:
            row_texts = []
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    row_texts.append(" | ".join(cells))
            if row_texts:
                section_idx += 1
                raw_parts.append((f"Table Section {section_idx}", " ".join(row_texts)))
    except Exception as exc:
        raise DocumentExtractionError(f"Unable to parse DOCX file: {exc}") from exc

    built = _build_segments(raw_parts)
    if built is None:
        raise DocumentExtractionError("The uploaded DOCX file contains no readable text.")
    return ExtractedDocument(
        filename=safe_name,
        file_type="docx",
        full_text=built.full_text,
        segments=built.segments,
        extracted_characters=built.extracted_characters,
        total_segments=built.total_segments,
    )


def resolve_span_location(start: int, end: int, segments: List[DocumentSegment]) -> Optional[str]:
    """Map a claim character range back to the document page or section label."""
    if not segments:
        return None
    for seg in segments:
        if start < seg.end_offset and end > seg.start_offset:
            return seg.location
    return segments[0].location

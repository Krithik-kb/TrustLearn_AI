"""Tests for Milestone 3: PDF, DOCX, and TXT document extraction and PS-2 verification."""

import io
import pytest
from docx import Document
from fastapi.testclient import TestClient

from backend.main import app


def _make_docx_bytes(paragraphs: list[str]) -> bytes:
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_minimal_pdf_bytes(text_lines: list[str] | None = None) -> bytes:
    """Build a valid single-page PDF with or without selectable text."""
    stream_cmds = "BT /F1 12 Tf 72 720 Td "
    if text_lines:
        escaped = " ".join(text_lines).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_cmds += f"({escaped}) Tj "
    stream_cmds += "ET"
    stream_bytes = stream_cmds.encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("latin-1")
        + stream_bytes
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets = []
    body = bytearray(header)
    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)
    xref_pos = len(body)
    body.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        body.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    body.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(body)


def test_verify_txt_document_with_section_provenance() -> None:
    client = TestClient(app)
    txt_content = (
        "A stack operates on a Last-In-First-Out (LIFO) order.\n\n"
        "A queue operates on a Last-In-First-Out (LIFO) order."
    ).encode("utf-8")

    res = client.post(
        "/api/v1/verify/document",
        files={"file": ("notes.txt", txt_content, "text/plain")},
        data={"source_context": "Computer Science - Data Structures"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["filename"] == "notes.txt"
    assert body["file_type"] == "txt"
    assert body["segment_count"] == 2
    assert body["claims_evaluated"] >= 2
    locations = [c["location"] for c in body["claim_details"]]
    assert "Section 1" in locations
    assert "Section 2" in locations
    labels = [c["label"] for c in body["claim_details"]]
    assert "SUPPORTED" in labels
    assert "CONTRADICTED" in labels


def test_verify_docx_document() -> None:
    client = TestClient(app)
    docx_bytes = _make_docx_bytes(
        [
            "Binary search runs in O(log n) time on sorted arrays.",
            "Quantum entanglement accelerates magnetic tape backup speeds.",
        ]
    )
    res = client.post(
        "/api/v1/verify/document",
        files={
            "file": (
                "lecture.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["file_type"] == "docx"
    assert body["segment_count"] == 2
    assert any(c["location"] == "Section 1" for c in body["claim_details"])


def test_verify_pdf_document_and_scanned_pdf_error() -> None:
    client = TestClient(app)
    pdf_bytes = _make_minimal_pdf_bytes(["A stack operates on a Last-In-First-Out (LIFO) order."])
    res = client.post(
        "/api/v1/verify/document",
        files={"file": ("handout.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["file_type"] == "pdf"
    assert body["segment_count"] == 1
    assert body["claim_details"][0]["location"] == "Page 1"
    assert body["claim_details"][0]["label"] == "SUPPORTED"

    # Scanned/empty-text PDF returns honest 422 explaining OCR extension
    blank_pdf = _make_minimal_pdf_bytes(None)
    res_blank = client.post(
        "/api/v1/verify/document",
        files={"file": ("scanned.pdf", blank_pdf, "application/pdf")},
    )
    assert res_blank.status_code == 422
    assert "OCR" in res_blank.json()["detail"]


def test_document_validation_rejects_unsupported_empty_and_oversized_files() -> None:
    client = TestClient(app)

    res_ext = client.post(
        "/api/v1/verify/document",
        files={"file": ("script.exe", b"MZ", "application/octet-stream")},
    )
    assert res_ext.status_code == 415

    res_empty = client.post(
        "/api/v1/verify/document",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert res_empty.status_code == 400

    oversized = b"A" * (5 * 1024 * 1024 + 1)
    res_big = client.post(
        "/api/v1/verify/document",
        files={"file": ("huge.txt", oversized, "text/plain")},
    )
    assert res_big.status_code == 413


def test_document_upload_allows_just_below_limit_and_aborts_streaming_early() -> None:
    import asyncio
    from fastapi import HTTPException
    from backend.api.v1.verify import UPLOAD_CHUNK_BYTES, _read_upload_with_limit
    from backend.services.document_extraction_service import MAX_DOCUMENT_BYTES

    client = TestClient(app)
    prefix = b"A stack operates on a Last-In-First-Out (LIFO) order.\n"
    just_below = prefix + b" " * (MAX_DOCUMENT_BYTES - len(prefix) - 1)
    assert len(just_below) == MAX_DOCUMENT_BYTES - 1

    res_ok = client.post(
        "/api/v1/verify/document",
        files={"file": ("just_below.txt", just_below, "text/plain")},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["file_type"] == "txt"

    class _FakeLargeUpload:
        def __init__(self) -> None:
            self.reads = 0
            self.closed = False

        async def read(self, size: int = -1) -> bytes:
            assert size == UPLOAD_CHUNK_BYTES
            self.reads += 1
            return b"x" * size

        async def close(self) -> None:
            self.closed = True

    fake_upload = _FakeLargeUpload()
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(_read_upload_with_limit(fake_upload, max_bytes=MAX_DOCUMENT_BYTES))  # type: ignore[arg-type]

    assert exc_info.value.status_code == 413
    assert fake_upload.closed is True
    # Must stop as soon as total exceeds MAX_DOCUMENT_BYTES (81 chunks of 64 KB = 5,308,416 > 5,242,880)
    assert fake_upload.reads == (MAX_DOCUMENT_BYTES // UPLOAD_CHUNK_BYTES) + 1

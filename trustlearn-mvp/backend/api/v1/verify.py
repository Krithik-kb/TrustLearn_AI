"""Official POST /api/v1/verify API endpoint adapter for PS-2."""

import hmac
import logging
import os
from typing import Optional
import uuid
from fastapi import APIRouter, File, Form, Header, HTTPException, Query, Request, UploadFile
from backend.auth.dependencies import get_current_session, require_csrf
from backend.db.repositories import (
    get_pre_delivery_by_idempotency_key,
    list_pre_delivery_history,
    record_pre_delivery_verification,
)
from backend.db.seed import ensure_database_seeded
from backend.schemas.api_v1 import (
    DocumentVerifyResponseV1,
    PreDeliveryAuditItemV1,
    PreDeliveryHistoryResponseV1,
    PreDeliveryPolicyV1,
    PreDeliveryVerifyRequestV1,
    PreDeliveryVerifyResponseV1,
    UrlVerifyRequestV1,
    UrlVerifyResponseV1,
    VerifyRequestV1,
    VerifyResponseV1,
)
from backend.services.document_extraction_service import (
    MAX_DOCUMENT_BYTES,
    DocumentExtractionError,
    DocumentValidationError,
    extract_document_text,
    resolve_span_location,
)
from backend.services.url_verification_service import (
    UnsafeUrlError,
    UrlFetchError,
    fetch_and_extract_url,
)
from backend.utils.rate_limiter import (
    document_verify_rate_limiter,
    get_client_ip,
    url_verify_rate_limiter,
    verify_rate_limiter,
)
from backend.services.ps2_analysis_service import PS2AnalysisService

router = APIRouter(prefix="/verify", tags=["Verification & Reliability (PS-2 Official V1)"])
logger = logging.getLogger(__name__)
ps2_service = PS2AnalysisService()


UPLOAD_CHUNK_BYTES = 64 * 1024


async def _read_upload_with_limit(
    file: UploadFile,
    max_bytes: int = MAX_DOCUMENT_BYTES,
) -> bytes:
    """Stream an UploadFile in bounded chunks, aborting at 413 before buffering oversized files."""
    buffer = bytearray()
    try:
        while True:
            chunk = await file.read(UPLOAD_CHUNK_BYTES)
            if not chunk:
                break
            buffer.extend(chunk)
            if len(buffer) > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"Uploaded file exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                )
        return bytes(buffer)
    finally:
        await file.close()


@router.post("", response_model=VerifyResponseV1)
def post_verify_v1(request: VerifyRequestV1, http_request: Request) -> VerifyResponseV1:
    """Official POST /api/v1/verify endpoint for AI hallucination detection & reliability scoring."""
    verify_rate_limiter.check(get_client_ip(http_request))
    if not request.response_text or not request.response_text.strip():
        raise HTTPException(status_code=400, detail="response_text must be a non-empty string.")

    try:
        return ps2_service.analyze_response(request=request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Unhandled error in POST /api/v1/verify")
        raise HTTPException(status_code=500, detail="Internal verification engine error.")


@router.post("/document", response_model=DocumentVerifyResponseV1)
async def post_verify_document_v1(
    http_request: Request,
    file: UploadFile = File(...),
    source_context: Optional[str] = Form(default=None),
) -> DocumentVerifyResponseV1:
    """Extract text from PDF, DOCX, or TXT and verify it via the shared PS-2 engine."""
    document_verify_rate_limiter.check(get_client_ip(http_request))
    raw_bytes = await _read_upload_with_limit(file, max_bytes=MAX_DOCUMENT_BYTES)
    try:
        extracted = extract_document_text(filename=file.filename or "", content=raw_bytes)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    except DocumentExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    try:
        base_result = ps2_service.analyze_response(
            VerifyRequestV1(
                response_text=extracted.full_text,
                source_context=source_context,
            )
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        logger.exception("Unhandled error in POST /api/v1/verify")
        raise HTTPException(status_code=500, detail="Internal verification engine error.")

    enriched_claims = [
        claim.model_copy(
            update={"location": resolve_span_location(claim.start, claim.end, extracted.segments)}
        )
        for claim in base_result.claim_details
    ]
    enriched_flagged = [
        span.model_copy(
            update={"location": resolve_span_location(span.start, span.end, extracted.segments)}
        )
        for span in base_result.flagged_spans
    ]

    return DocumentVerifyResponseV1(
        **base_result.model_dump(exclude={"claim_details", "flagged_spans"}),
        claim_details=enriched_claims,
        flagged_spans=enriched_flagged,
        filename=extracted.filename,
        file_type=extracted.file_type,
        extracted_characters=extracted.extracted_characters,
        segment_count=extracted.total_segments,
    )


@router.post("/url", response_model=UrlVerifyResponseV1)
def post_verify_url_v1(request: UrlVerifyRequestV1, http_request: Request) -> UrlVerifyResponseV1:
    """Safely fetch an external educational URL and verify it via the shared PS-2 engine."""
    url_verify_rate_limiter.check(get_client_ip(http_request))
    try:
        extracted = fetch_and_extract_url(request.url)
    except UnsafeUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except UrlFetchError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    try:
        base_result = ps2_service.analyze_response(
            VerifyRequestV1(
                response_text=extracted.extracted_text,
                source_context=request.source_context,
            )
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        logger.exception("Unhandled error in POST /api/v1/verify")
        raise HTTPException(status_code=500, detail="Internal verification engine error.")

    enriched_claims = [
        claim.model_copy(update={"location": extracted.final_url})
        for claim in base_result.claim_details
    ]
    enriched_flagged = [
        span.model_copy(update={"location": extracted.final_url})
        for span in base_result.flagged_spans
    ]

    return UrlVerifyResponseV1(
        **base_result.model_dump(exclude={"claim_details", "flagged_spans"}),
        claim_details=enriched_claims,
        flagged_spans=enriched_flagged,
        fetched_url=extracted.final_url,
        page_title=extracted.page_title,
        content_type=extracted.content_type,
        extracted_characters=extracted.extracted_characters,
    )


def _require_integration_auth(
    http_request: Request,
    require_csrf_header: bool,
    service_token: Optional[str],
) -> None:
    """Authenticate either via X-Service-Token or HttpOnly session (+ CSRF on mutations)."""
    configured_service_token = os.getenv("TRUSTLEARN_SERVICE_TOKEN", "").strip()
    if configured_service_token and service_token:
        if hmac.compare_digest(service_token.strip(), configured_service_token):
            return
        raise HTTPException(status_code=401, detail="Invalid service integration token.")

    session = get_current_session(http_request)
    if require_csrf_header:
        require_csrf(request=http_request, session=session)


def _evaluate_release_policy(
    base_result: VerifyResponseV1,
    policy: PreDeliveryPolicyV1,
) -> tuple[str, bool, bool]:
    """Determine (release_decision, released, regeneration_requested) from PS-2 output and policy."""
    labels = {c.label for c in base_result.claim_details}
    has_contradiction = "CONTRADICTED" in labels or base_result.verdict == "fabricated"
    has_insufficient = "INSUFFICIENT_EVIDENCE" in labels or base_result.verdict == "unverifiable"

    if (policy.block_on_contradiction and has_contradiction) or (
        base_result.reliability_score < policy.review_reliability_score
    ):
        return "BLOCK", False, True

    if (
        base_result.reliability_score < policy.min_reliability_score
        or (policy.require_no_insufficient_evidence and has_insufficient)
        or "PARTIALLY_SUPPORTED" in labels
    ):
        return "REVIEW", False, True

    return "RELEASE", True, False


def run_pre_delivery_verification(request: PreDeliveryVerifyRequestV1) -> PreDeliveryVerifyResponseV1:
    """Execute PS-2 verification, policy gating, and SQLite audit persistence."""
    ensure_database_seeded()

    if request.idempotency_key:
        cached = get_pre_delivery_by_idempotency_key(request.idempotency_key)
        if cached is not None:
            return PreDeliveryVerifyResponseV1(**cached)

    base_result = ps2_service.analyze_response(
        VerifyRequestV1(
            response_text=request.response_text,
            source_context=request.source_context,
        )
    )

    decision, released, regen = _evaluate_release_policy(base_result, request.policy)
    req_id = f"pdv_{uuid.uuid4().hex[:16]}"
    result_dict = base_result.model_dump()
    result_dict.update(
        {
            "release_decision": decision,
            "released": released,
            "regeneration_requested": regen,
            "policy_applied": request.policy.model_dump(),
        }
    )

    stored = record_pre_delivery_verification(
        request_id=req_id,
        idempotency_key=request.idempotency_key,
        source_system=request.source_system,
        content_key=request.content_key,
        parent_request_id=request.parent_request_id,
        response_text=request.response_text,
        reliability_score=base_result.reliability_score,
        verdict=base_result.verdict,
        release_decision=decision,
        released=released,
        regeneration_requested=regen,
        policy_dict=request.policy.model_dump(),
        result_payload=result_dict,
    )
    return PreDeliveryVerifyResponseV1(**stored)


@router.post("/pre-delivery", response_model=PreDeliveryVerifyResponseV1)
def post_verify_pre_delivery_v1(
    request: PreDeliveryVerifyRequestV1,
    http_request: Request,
    x_service_token: Optional[str] = Header(default=None, alias="X-Service-Token"),
) -> PreDeliveryVerifyResponseV1:
    """Pre-delivery verification gate for chatbots and LMS authoring pipelines."""
    _require_integration_auth(
        http_request=http_request,
        require_csrf_header=True,
        service_token=x_service_token,
    )
    try:
        return run_pre_delivery_verification(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        logger.exception("Unhandled error in POST /api/v1/verify")
        raise HTTPException(status_code=500, detail="Internal verification engine error.")


@router.get("/pre-delivery/history", response_model=PreDeliveryHistoryResponseV1)
def get_pre_delivery_history_v1(
    http_request: Request,
    source_system: Optional[str] = Query(default=None),
    content_key: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_service_token: Optional[str] = Header(default=None, alias="X-Service-Token"),
) -> PreDeliveryHistoryResponseV1:
    """Return paginated pre-delivery verification audit history and version lineage."""
    _require_integration_auth(
        http_request=http_request,
        require_csrf_header=False,
        service_token=x_service_token,
    )
    ensure_database_seeded()
    total, items = list_pre_delivery_history(
        source_system=source_system,
        content_key=content_key,
        limit=limit,
        offset=offset,
    )
    return PreDeliveryHistoryResponseV1(
        total=total,
        limit=limit,
        offset=offset,
        items=[PreDeliveryAuditItemV1(**item) for item in items],
    )

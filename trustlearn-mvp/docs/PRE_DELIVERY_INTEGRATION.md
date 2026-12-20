# TrustLearn Chatbot & LMS Pre-Delivery Verification API

TrustLearn provides an authenticated pre-delivery verification gate so external chatbots and LMS authoring tools can verify AI-generated educational content **before** delivering it to students.

> **Important Scope Note:** TrustLearn verifies content explicitly submitted to its API by an integrated chatbot or LMS pipeline. It does not automatically intercept or monitor unintegrated third-party chatbots.

## Authentication

Callers must authenticate using either:
1. **`X-Service-Token` header** matching `TRUSTLEARN_SERVICE_TOKEN` configured on the backend, **or**
2. An authenticated **HttpOnly session cookie (`trustlearn_session`)** + **`X-CSRF-Token` header** for mutations.

## Endpoints

### 1. `POST /api/v1/verify/pre-delivery`

Submits an AI-generated draft for PS-2 claim extraction, evidence verification, policy evaluation, and SQLite audit logging.

**Request Body:**
```json
{
  "source_system": "campus_tutor_bot",
  "content_key": "stack-intro-01",
  "parent_request_id": null,
  "idempotency_key": "req-2026-001",
  "response_text": "A stack operates on a First-In-First-Out (FIFO) order.",
  "source_context": "Computer Science - Data Structures",
  "policy": {
    "min_reliability_score": 80.0,
    "review_reliability_score": 55.0,
    "block_on_contradiction": true,
    "require_no_insufficient_evidence": false
  }
}
```

**Release Decisions:**
- `RELEASE` (`released: true`, `regeneration_requested: false`): Draft satisfies all configured policy thresholds.
- `REVIEW` (`released: false`, `regeneration_requested: true`): Draft has partial support, insufficient evidence (if required), or score between `review_reliability_score` and `min_reliability_score`.
- `BLOCK` (`released: false`, `regeneration_requested: true`): Draft contains a contradicted claim (when `block_on_contradiction: true`) or scores below `review_reliability_score`.

**Regeneration Loop:**
When `regeneration_requested` is `true`, the integrating LMS/chatbot should use `issues` and `correction_recommendations` to regenerate the draft and re-submit it with `parent_request_id` set to the prior `request_id` and the same `content_key`. TrustLearn automatically increments `version`.

### 2. `GET /api/v1/verify/pre-delivery/history`

Returns paginated versioned audit history filtered by optional `source_system` and `content_key`.

## Safe Failure Behavior

If TrustLearn is unavailable (`5xx`, timeout, or network error), integrating clients should **fail closed** (withhold unverified AI output or fall back to human-authored material) rather than silently releasing unverified claims.

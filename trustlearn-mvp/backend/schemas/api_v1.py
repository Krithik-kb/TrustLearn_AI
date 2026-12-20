"""Pydantic schemas for Official AMYPO API v1 Endpoints."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator
from backend.schemas.ranking import CandidateInput


class RecommendContext(BaseModel):
    """Optional contextual metadata for recommendation requests."""
    current_topic: Optional[str] = Field(
        None,
        json_schema_extra={"example": "TOPIC_001"},
        description="Optional active or focus topic identifier (e.g., TOPIC_001 or 'Arrays')"
    )


class RecommendRequest(BaseModel):
    """Official POST /api/v1/recommend request contract."""
    student_id: str = Field(
        ...,
        json_schema_extra={"example": "STU_001"},
        description="Target student identifier"
    )
    top_k: int = Field(
        5,
        ge=1,
        le=50,
        description="Number of recommendations to return (1 <= top_k <= 50)"
    )
    context: Optional[RecommendContext] = Field(
        default=None,
        description="Optional session or topic context"
    )
    candidates: Optional[List[CandidateInput]] = Field(
        default=None,
        description="Optional candidate content items with claims for PS-2 safety-aware ranking",
    )


class RecommendationItemV1(BaseModel):
    """Official individual recommendation item schema."""
    content_id: str = Field(..., description="Unique learning content identifier")
    title: str = Field(..., description="Content title")
    score: float = Field(..., description="Final recommendation score [0.0 - 1.0]")
    reason: str = Field(..., description="Grounded, human-readable rationale")


class RecommendResponse(BaseModel):
    """Official POST /api/v1/recommend response contract."""
    student_id: str = Field(..., description="Target student identifier")
    generated_at: str = Field(..., description="ISO-8601 timestamp when recommendations were generated")
    recommendations: List[RecommendationItemV1] = Field(..., description="List of top_k recommended items")


class TopicMasteryItem(BaseModel):
    """Topic-level student mastery detail."""
    topic_id: str = Field(..., description="Unique topic identifier")
    topic_name: str = Field(..., description="Name of the topic")
    assessment_score: float = Field(..., description="Numerical assessment score (0.0 - 100.0)")
    mastery_level: str = Field(..., description="Mastery classification (weakness, developing, mastery)")
    questions_attempted: int = Field(..., description="Total questions attempted")
    questions_correct: int = Field(..., description="Total questions answered correctly")


class MasteryResponse(BaseModel):
    """Official GET /api/v1/students/{student_id}/mastery response contract."""
    student_id: str = Field(..., description="Student identifier")
    student_name: str = Field(..., description="Student name")
    programming_experience: str = Field(..., description="Student experience level")
    learning_preference: str = Field(..., description="Preferred learning format")
    primary_weaknesses: List[str] = Field(default_factory=list, description="List of weak topic IDs (<60%)")
    developing_topics: List[str] = Field(default_factory=list, description="List of developing topic IDs (60%-79.9%)")
    mastered_topics: List[str] = Field(default_factory=list, description="List of mastered topic IDs (>=80%)")
    topic_mastery: List[TopicMasteryItem] = Field(default_factory=list, description="Detailed per-topic mastery metrics")


class StudentGoalUpsertRequestV1(BaseModel):
    """Request contract for setting or updating a student's topic goal."""

    topic_id: str = Field(..., min_length=1, description="Target topic identifier")
    target_score: float = Field(..., ge=0.0, le=100.0, description="Target mastery score [0.0-100.0]")


class StudentGoalV1(BaseModel):
    """Persisted student learning goal."""

    goal_id: int
    student_id: str
    topic_id: str
    topic_name: str
    target_score: float
    status: Literal["active", "completed", "cancelled"]
    created_at: str
    updated_at: str


class StudentGoalListResponseV1(BaseModel):
    """List of persisted goals for one student."""

    student_id: str
    goals: List[StudentGoalV1] = Field(default_factory=list)


class RecommendationHistoryItemV1(BaseModel):
    """Persisted generated recommendation set."""

    recommendation_id: int
    student_id: str
    generated_at: str
    context_topic_id: Optional[str] = None
    top_k: int
    recommendations: List[Dict[str, Any]] = Field(default_factory=list)


class RecommendationHistoryResponseV1(BaseModel):
    """Paginated recommendation history."""

    student_id: str
    total: int
    limit: int
    offset: int
    items: List[RecommendationHistoryItemV1] = Field(default_factory=list)


from backend.schemas.verification import EvidenceItem


class HealthResponseV1(BaseModel):
    """Official GET /api/v1/health response contract."""
    status: str = Field(..., description="System health status")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="System version")


class VerifyRequestV1(BaseModel):
    """Official POST /api/v1/verify request contract."""
    response_text: str = Field(
        ...,
        min_length=1,
        json_schema_extra={"example": "A stack operates on a Last-In-First-Out (LIFO) order."},
        description="Full AI-generated text response to verify"
    )
    source_context: Optional[str] = Field(
        default=None,
        json_schema_extra={"example": "Official Computer Science Textbook Section 3.2"},
        description="Optional reference text or source documentation provided as context"
    )


class FlaggedSpanV1(BaseModel):
    """Schema for individual flagged text span in AI response."""
    text: str = Field(..., description="Original claim text span")
    start: int = Field(..., ge=0, description="Start character offset in response_text")
    end: int = Field(..., ge=0, description="End character offset in response_text")
    label: str = Field(..., description="Verification classification (CONTRADICTED, PARTIALLY_SUPPORTED, INSUFFICIENT_EVIDENCE)")
    reason: str = Field(..., description="Short explanation of why the span was flagged")
    explanation: str = Field(..., description="Detailed factual explanation")
    location: Optional[str] = Field(default=None, description="Document page or section provenance when available")
    evidence: List[EvidenceItem] = Field(default_factory=list, description="Retrieved evidence items supporting or contradicting this span")


class ClaimDetailV1(BaseModel):
    """Schema for every evaluated claim span (including SUPPORTED claims) with traceable evidence."""
    text: str = Field(..., description="Original claim text span")
    start: int = Field(..., ge=0, description="Start character offset in response_text")
    end: int = Field(..., ge=0, description="End character offset in response_text")
    label: str = Field(..., description="Verification classification (SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED, INSUFFICIENT_EVIDENCE)")
    epistemic_type: str = Field(default="FACT", description="Epistemic classification (FACT, ASSUMPTION, OPINION, GENERATED_INFERENCE)")
    citation_issues: List[str] = Field(default_factory=list, description="Inline citation or URL validation warnings")
    explanation: str = Field(..., description="Detailed factual explanation")
    location: Optional[str] = Field(default=None, description="Document page or section provenance when available")
    sufficiency_level: Optional[str] = Field(default=None, description="Claim-level evidence sufficiency (SUFFICIENT, PARTIAL, INSUFFICIENT)")
    sufficiency_score: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Claim-level evidence sufficiency score [0.0 - 1.0]")
    evidence: List[EvidenceItem] = Field(default_factory=list, description="Retrieved evidence items for this claim")


class EvidenceCoverageSummaryV1(BaseModel):
    """Quantified response-level and claim-level evidence coverage summary."""

    verifiable_factual_claims: int = Field(..., ge=0)
    non_factual_statements: int = Field(..., ge=0)
    supported_claims: int = Field(..., ge=0)
    partially_supported_claims: int = Field(..., ge=0)
    contradicted_claims: int = Field(..., ge=0)
    unverifiable_claims: int = Field(..., ge=0)
    covered_factual_claims: int = Field(..., ge=0)
    evidence_coverage_percent: float = Field(..., ge=0.0, le=100.0)
    factual_correctness_percent: float = Field(..., ge=0.0, le=100.0)
    calculation_summary: str


class InternalContradictionFindingV1(BaseModel):
    """Detected contradiction between two separate spans within the same response."""

    claim_a_text: str
    claim_a_start: int = Field(..., ge=0)
    claim_a_end: int = Field(..., ge=0)
    claim_b_text: str
    claim_b_start: int = Field(..., ge=0)
    claim_b_end: int = Field(..., ge=0)
    conflict_type: str
    explanation: str


class ReliabilityBreakdownV1(BaseModel):
    """Transparent component breakdown of the aggregated reliability score."""

    factual_support_component: float = Field(..., ge=0.0, le=1.0)
    evidence_sufficiency_component: float = Field(..., ge=0.0, le=1.0)
    internal_consistency_component: float = Field(..., ge=0.0, le=1.0)
    contradiction_penalty_applied: float = Field(..., ge=0.0, le=100.0)
    weights: Dict[str, float] = Field(default_factory=dict)
    methodology_note: str


class HumanReviewPriorityV1(BaseModel):
    """Explainable human review prioritisation recommendation."""

    priority_level: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    priority_score: float = Field(..., ge=0.0, le=1.0)
    recommended_action: Literal["BLOCK", "REVIEW", "RELEASE"]
    reasons: List[str] = Field(default_factory=list)


class VerifyResponseV1(BaseModel):
    """Official POST /api/v1/verify response contract."""
    reliability_score: float = Field(..., ge=0.0, le=100.0, description="Aggregated reliability score [0.0 - 100.0]")
    hallucination_probability: float = Field(..., ge=0.0, le=1.0, description="Estimated hallucination risk [0.0 - 1.0]")
    confidence: float = Field(..., ge=0.0, le=1.0, description="System evaluation confidence estimate [0.0 - 1.0]")
    factual_consistency: float = Field(..., ge=0.0, le=1.0, description="Factual agreement consistency ratio [0.0 - 1.0]")
    source_credibility: float = Field(..., ge=0.0, le=1.0, description="Average evidence source authority rating [0.0 - 1.0]")
    verdict: str = Field(..., description="Overall trustworthiness classification (trustworthy, partially_reliable, misleading, fabricated, unverifiable)")
    flagged_spans: List[FlaggedSpanV1] = Field(default_factory=list, description="List of flagged claim spans requiring review")
    claim_details: List[ClaimDetailV1] = Field(default_factory=list, description="All evaluated claim spans with traceable evidence provenance")
    claims_evaluated: int = Field(..., ge=0, description="Total claim spans extracted and evaluated")
    issues: List[str] = Field(default_factory=list, description="Summary list of identified factual issues")
    correction_recommendations: List[str] = Field(default_factory=list, description="Actionable recommendations for revising flagged claims")
    explanation: str = Field(..., description="Comprehensive summary explanation of the verification assessment")
    evidence_coverage: Optional[EvidenceCoverageSummaryV1] = Field(default=None, description="Evidence coverage quantification summary")
    evidence_sufficiency: Optional[str] = Field(default=None, description="Overall evidence sufficiency classification (SUFFICIENT, PARTIAL, INSUFFICIENT)")
    internal_contradictions: List[InternalContradictionFindingV1] = Field(default_factory=list, description="Self-contradictions detected across claims within the response")
    reliability_breakdown: Optional[ReliabilityBreakdownV1] = Field(default=None, description="Transparent mathematical breakdown of reliability_score")
    human_review_priority: Optional[HumanReviewPriorityV1] = Field(default=None, description="Explainable human review prioritisation")
    hallucination_probability_limitation: Optional[str] = Field(default=None, description="Calibration limitation notice for heuristic probability estimates")


class RevisionComparisonV1(BaseModel):
    """Transparent before-and-after summary for a corrected verification response."""
    trust_score_delta: float = Field(..., description="Revised TrustScore minus original TrustScore")
    verdict_changed: bool
    original_verdict: str
    revised_verdict: str
    flagged_claim_count_before: int = Field(..., ge=0)
    flagged_claim_count_after: int = Field(..., ge=0)
    unresolved_issue_count_before: int = Field(..., ge=0)
    unresolved_issue_count_after: int = Field(..., ge=0)
    evidence_coverage_delta: float = Field(..., description="Revised evidence coverage percentage minus original")
    factual_correctness_delta: float = Field(..., description="Revised factual correctness percentage minus original")
    improved: bool
    guidance: List[str] = Field(default_factory=list)


class VerificationRevisionRequestV1(BaseModel):
    """Request contract for submitting and re-verifying a revised response."""
    original_response_text: str = Field(..., min_length=1, description="Original response that was previously verified")
    revised_response_text: str = Field(..., min_length=1, description="Student or integrator-revised response")
    source_context: Optional[str] = Field(default=None, description="Optional subject or curriculum context")
    chain_id: Optional[str] = Field(default=None, max_length=64, description="Revision chain ID for extending an existing chain")
    parent_revision_id: Optional[str] = Field(default=None, max_length=64, description="Optional prior revision ID in the same correction chain")


class VerificationRevisionResponseV1(BaseModel):
    """Persisted before-and-after PS-2 correction audit."""
    revision_id: str
    chain_id: str
    owner_token: Optional[str] = Field(default=None, description="Owner capability returned only when a new chain is created")
    expires_at: Optional[str] = None
    parent_revision_id: Optional[str] = None
    original_response_text: str
    revised_response_text: str
    source_context: Optional[str] = None
    original_verification: VerifyResponseV1
    revised_verification: VerifyResponseV1
    comparison: RevisionComparisonV1
    created_at: str


class DocumentVerifyResponseV1(VerifyResponseV1):
    """Response contract for POST /api/v1/verify/document."""

    filename: str = Field(..., description="Sanitized uploaded filename")
    file_type: str = Field(..., description="Detected document format (pdf, docx, txt)")
    extracted_characters: int = Field(..., ge=1, description="Number of extracted characters verified")
    segment_count: int = Field(..., ge=1, description="Number of extracted pages or sections")


class UrlVerifyRequestV1(BaseModel):
    """Request contract for POST /api/v1/verify/url."""

    url: str = Field(..., min_length=1, max_length=2048, description="Public educational HTTP/HTTPS URL to verify")
    source_context: Optional[str] = Field(default=None, description="Optional subject context hint")


class UrlVerifyResponseV1(VerifyResponseV1):
    """Response contract for POST /api/v1/verify/url."""

    fetched_url: str = Field(..., description="Final validated URL that was verified")
    page_title: Optional[str] = Field(default=None, description="Extracted HTML title if available")
    content_type: str = Field(..., description="Detected MIME content type")
    extracted_characters: int = Field(..., ge=1, description="Number of extracted characters verified")


class PreDeliveryPolicyV1(BaseModel):
    """Configurable pass/review/block policy for chatbot and LMS pre-delivery verification."""

    min_reliability_score: float = Field(default=80.0, ge=0.0, le=100.0)
    review_reliability_score: float = Field(default=55.0, ge=0.0, le=100.0)
    block_on_contradiction: bool = Field(default=True)
    require_no_insufficient_evidence: bool = Field(default=False)


class PreDeliveryVerifyRequestV1(BaseModel):
    """Request contract for POST /api/v1/verify/pre-delivery."""

    response_text: str = Field(..., min_length=1, description="AI-generated educational draft to verify before delivery")
    source_context: Optional[str] = Field(default=None, description="Optional subject or curriculum context")
    source_system: str = Field(default="lms_chatbot", min_length=1, max_length=64, description="Integrating LMS or chatbot identifier")
    content_key: str = Field(..., min_length=1, max_length=128, description="Stable key grouping revisions of the same draft")
    parent_request_id: Optional[str] = Field(default=None, description="Prior request_id when submitting a regenerated/corrected draft")
    idempotency_key: Optional[str] = Field(default=None, max_length=128, description="Idempotency key preventing duplicate audit records")
    policy: PreDeliveryPolicyV1 = Field(default_factory=PreDeliveryPolicyV1)


class PreDeliveryVerifyResponseV1(VerifyResponseV1):
    """Response contract for POST /api/v1/verify/pre-delivery."""

    request_id: str
    idempotency_key: Optional[str] = None
    source_system: str
    content_key: str
    version: int = Field(..., ge=1)
    parent_request_id: Optional[str] = None
    release_decision: Literal["RELEASE", "REVIEW", "BLOCK"]
    released: bool
    regeneration_requested: bool
    policy_applied: PreDeliveryPolicyV1
    created_at: str
    duplicate: bool = False


class PreDeliveryAuditItemV1(BaseModel):
    """Audit history summary for GET /api/v1/verify/pre-delivery/history."""

    request_id: str
    idempotency_key: Optional[str] = None
    source_system: str
    content_key: str
    version: int
    parent_request_id: Optional[str] = None
    reliability_score: float
    verdict: str
    release_decision: Literal["RELEASE", "REVIEW", "BLOCK"]
    released: bool
    regeneration_requested: bool
    created_at: str


class PreDeliveryHistoryResponseV1(BaseModel):
    """Paginated response contract for GET /api/v1/verify/pre-delivery/history."""

    total: int = Field(..., ge=0)
    limit: int = Field(..., ge=1)
    offset: int = Field(..., ge=0)
    items: List[PreDeliveryAuditItemV1] = Field(default_factory=list)


class TutorMessageRequestV1(BaseModel):
    """Request contract for POST /api/v1/students/{student_id}/tutor/messages."""

    message: str = Field(..., min_length=1, max_length=2000, description="Student question or prompt")
    topic_id: Optional[str] = Field(default=None, description="Optional target topic ID")
    intent: Literal["explanation", "example", "hint", "practice"] = Field(
        default="explanation", description="Requested tutoring mode"
    )
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class TutorMessageItemV1(BaseModel):
    """Persisted student or tutor message with pre-delivery verification provenance."""

    message_id: int
    student_id: str
    role: Literal["student", "tutor"]
    message_text: str
    topic_id: Optional[str] = None
    intent: str = "explanation"
    verification_request_id: Optional[str] = None
    release_decision: Optional[Literal["RELEASE", "REVIEW", "BLOCK"]] = None
    released: bool = True
    verification_report: Optional[PreDeliveryVerifyResponseV1] = None
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: str


class TutorPersonalizationSummaryV1(BaseModel):
    """Personalization context applied to the tutor turn."""

    student_id: str
    student_name: str
    query_category: Literal["navigation_help", "learning_content", "personalized_guidance"] = (
        "learning_content"
    )
    resolved_topic_id: Optional[str] = None
    resolved_topic_name: Optional[str] = None
    weak_topics: List[str] = Field(default_factory=list)
    mode: str = "retrieval_grounded_offline"


class TutorMessageResponseV1(BaseModel):
    """Response contract for POST /api/v1/students/{student_id}/tutor/messages."""

    student_message: TutorMessageItemV1
    tutor_message: TutorMessageItemV1
    personalization_summary: TutorPersonalizationSummaryV1


class TutorHistoryResponseV1(BaseModel):
    """Response contract for GET /api/v1/students/{student_id}/tutor/messages."""

    student_id: str
    total: int = Field(..., ge=0)
    limit: int = Field(..., ge=1)
    offset: int = Field(..., ge=0)
    messages: List[TutorMessageItemV1] = Field(default_factory=list)


class StudentSummaryV1(BaseModel):
    """Official student profile summary for GET /api/v1/students."""

    student_id: str = Field(..., description="Unique student identifier")
    name: str = Field(..., description="Student full name")
    course: str = Field(..., description="Enrolled degree or course")
    semester: int = Field(..., ge=1, description="Current semester number")
    overall_score: float = Field(..., ge=0.0, le=100.0, description="Overall student score (0.0 - 100.0)")
    learning_preference: str = Field(..., description="Preferred learning format")
    time_available_minutes: int = Field(..., ge=0, description="Available daily study time in minutes")
    programming_experience: str = Field(..., description="Self-reported programming experience level")
    synthetic: bool = Field(..., description="Whether the student record is synthetic")


class StudentListResponseV1(BaseModel):
    """Official GET /api/v1/students paginated response contract."""

    total: int = Field(..., ge=0, description="Total matching students")
    limit: int = Field(..., ge=1, description="Page size limit")
    offset: int = Field(..., ge=0, description="Pagination offset")
    students: List[StudentSummaryV1] = Field(default_factory=list, description="List of matching students")


class ContentItemV1(BaseModel):
    """Official learning content item for GET /api/v1/content."""

    content_id: str = Field(..., description="Unique learning content identifier")
    title: str = Field(..., description="Content title")
    topic_id: str = Field(..., description="Associated topic identifier")
    topic_name: str = Field(..., description="Associated topic name")
    subject: str = Field(..., description="Associated subject area")
    content_type: str = Field(..., description="Format type (article, video, tutorial, practice, quiz)")
    difficulty: str = Field(..., description="Difficulty level")
    estimated_minutes: int = Field(..., ge=0, description="Estimated completion time in minutes")
    description: str = Field(..., description="Content description")
    learning_objective: str = Field(..., description="Target learning objective")
    source_type: str = Field(..., description="Source classification")
    source_name: str = Field(..., description="Source publisher or institution")
    source_url: str = Field(..., description="Reference URL")
    synthetic: bool = Field(..., description="Whether the content metadata is synthetic")


class ContentListResponseV1(BaseModel):
    """Official GET /api/v1/content paginated response contract."""

    total: int = Field(..., ge=0, description="Total matching learning content items")
    limit: int = Field(..., ge=1, description="Page size limit")
    offset: int = Field(..., ge=0, description="Pagination offset")
    items: List[ContentItemV1] = Field(default_factory=list, description="List of matching learning content items")


ProgressStatus = Literal["not_started", "in_progress", "completed"]
EngagementEventType = Literal[
    "content_viewed",
    "content_started",
    "content_completed",
    "bookmark_added",
    "quiz_attempted",
    "recommendation_clicked",
]


class ProgressUpsertRequestV1(BaseModel):
    """Request contract for PUT /api/v1/students/{student_id}/progress/{content_id}."""

    status: ProgressStatus = Field(..., description="Learning progress status")
    progress_percent: float = Field(..., ge=0.0, le=100.0, description="Completion percentage [0.0 - 100.0]")
    time_spent_minutes: int = Field(0, ge=0, description="Cumulative time spent in minutes")


class ProgressPatchRequestV1(BaseModel):
    """Request contract for PATCH /api/v1/students/{student_id}/progress/{content_id}."""

    status: Optional[ProgressStatus] = Field(default=None, description="Updated learning progress status")
    progress_percent: Optional[float] = Field(
        default=None, ge=0.0, le=100.0, description="Updated completion percentage [0.0 - 100.0]"
    )
    time_spent_minutes: Optional[int] = Field(
        default=None, ge=0, description="Updated cumulative time spent in minutes"
    )

    @model_validator(mode="after")
    def validate_at_least_one_field(self) -> "ProgressPatchRequestV1":
        if (
            self.status is None
            and self.progress_percent is None
            and self.time_spent_minutes is None
        ):
            raise ValueError("At least one of status, progress_percent, or time_spent_minutes must be provided.")
        return self


class LearningProgressItemV1(BaseModel):
    """Learning progress record returned by student progress endpoints."""

    progress_id: int = Field(..., description="Unique progress record ID")
    student_id: str = Field(..., description="Student identifier")
    content_id: str = Field(..., description="Learning content identifier")
    content_title: str = Field(..., description="Learning content title")
    topic_id: str = Field(..., description="Associated topic identifier")
    topic_name: str = Field(..., description="Associated topic name")
    status: ProgressStatus = Field(..., description="Current progress status")
    progress_percent: float = Field(..., ge=0.0, le=100.0, description="Completion percentage [0.0 - 100.0]")
    time_spent_minutes: int = Field(..., ge=0, description="Cumulative time spent in minutes")
    last_accessed_at: Optional[str] = Field(default=None, description="UTC ISO-8601 last access timestamp")
    updated_at: str = Field(..., description="UTC ISO-8601 update timestamp")
    completed_at: Optional[str] = Field(default=None, description="UTC ISO-8601 completion timestamp")


class LearningProgressListResponseV1(BaseModel):
    """Paginated response contract for GET /api/v1/students/{student_id}/progress."""

    student_id: str = Field(..., description="Target student identifier")
    total: int = Field(..., ge=0, description="Total matching progress records")
    limit: int = Field(..., ge=1, description="Page size limit")
    offset: int = Field(..., ge=0, description="Pagination offset")
    items: List[LearningProgressItemV1] = Field(default_factory=list, description="Learning progress items")


class EngagementEventCreateRequestV1(BaseModel):
    """Request contract for POST /api/v1/students/{student_id}/engagement-events."""

    event_type: EngagementEventType = Field(..., description="Controlled engagement event type")
    content_id: Optional[str] = Field(default=None, description="Optional referenced content_id")
    duration_seconds: int = Field(0, ge=0, description="Event duration in seconds")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Optional structured event metadata")


class EngagementEventItemV1(BaseModel):
    """Recorded engagement event returned by engagement-events endpoints."""

    event_id: int = Field(..., description="Unique append-only event ID")
    student_id: str = Field(..., description="Student identifier")
    content_id: Optional[str] = Field(default=None, description="Optional referenced content_id")
    topic_id: Optional[str] = Field(default=None, description="Resolved topic_id if content_id provided")
    event_type: EngagementEventType = Field(..., description="Controlled engagement event type")
    duration_seconds: int = Field(..., ge=0, description="Event duration in seconds")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Structured event metadata")
    created_at: str = Field(..., description="UTC ISO-8601 event creation timestamp")


class EngagementEventListResponseV1(BaseModel):
    """Paginated response contract for GET /api/v1/students/{student_id}/engagement-events."""

    student_id: str = Field(..., description="Target student identifier")
    total: int = Field(..., ge=0, description="Total matching engagement events")
    limit: int = Field(..., ge=1, description="Page size limit")
    offset: int = Field(..., ge=0, description="Pagination offset")
    events: List[EngagementEventItemV1] = Field(default_factory=list, description="Engagement event history")


UserRole = Literal["student", "admin"]


class LoginRequestV1(BaseModel):
    """Request contract for POST /api/v1/auth/login."""

    username: str = Field(..., min_length=1, description="Username or email address")
    password: str = Field(..., min_length=1, description="Account password")


class AuthenticatedUserV1(BaseModel):
    """Sanitized authenticated user profile (never includes password hashes)."""

    user_id: int = Field(..., description="Unique user account ID")
    username: str = Field(..., description="Unique username")
    email: str = Field(..., description="Unique email address")
    role: UserRole = Field(..., description="Authorization role (student or admin)")
    student_id: Optional[str] = Field(default=None, description="Linked student_id for student accounts")


class AuthSessionResponseV1(BaseModel):
    """Response contract for /api/v1/auth/login and /api/v1/auth/me."""

    user: AuthenticatedUserV1 = Field(..., description="Authenticated user profile")
    csrf_token: str = Field(..., description="Session-bound CSRF token for state-changing requests")
    expires_at: str = Field(..., description="UTC ISO-8601 session expiration timestamp")


class LogoutResponseV1(BaseModel):
    """Response contract for POST /api/v1/auth/logout."""

    status: str = Field(..., description="Logout status")
    message: str = Field(..., description="Confirmation message")


class TopicQuestionItemV1(BaseModel):
    """Question item returned to students (never includes correct_option or explanation)."""

    question_id: str = Field(..., description="Unique question identifier")
    topic_id: str = Field(..., description="Topic identifier")
    question_text: str = Field(..., description="Question prompt")
    options: Dict[str, str] = Field(..., description="Answer choices keyed by A, B, C, D")
    difficulty: str = Field(..., description="Question difficulty level")
    synthetic: bool = Field(..., description="False for curated questions, True for synthetic/demo")
    source_note: str = Field(default="", description="Provenance/curation note")


class TopicQuestionsResponseV1(BaseModel):
    """Response contract for GET /api/v1/topics/{topic_id}/questions."""

    topic_id: str = Field(..., description="Topic identifier")
    topic_name: str = Field(..., description="Topic name")
    total: int = Field(..., ge=0, description="Number of returned questions")
    questions: List[TopicQuestionItemV1] = Field(default_factory=list)


class AssessmentAnswerInputV1(BaseModel):
    """Single selected MCQ answer submitted by a student."""

    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(..., min_length=1, description="Question identifier")
    selected_option: Literal["A", "B", "C", "D"] = Field(
        ..., description="Selected option letter (A, B, C, or D)"
    )


class AssessmentQuestionResultV1(BaseModel):
    """Server-graded per-question feedback."""

    question_id: str
    question_text: str
    selected_option: str
    correct_option: str
    is_correct: bool
    explanation: str


class AssessmentSubmitRequestV1(BaseModel):
    """Request contract for POST /api/v1/students/{student_id}/assessments.

    Rejects client-submitted scores or counts via extra='forbid'; grading is strictly server-side.
    """

    model_config = ConfigDict(extra="forbid")

    topic_id: str = Field(..., min_length=1, description="Target topic identifier (e.g., TOPIC_001)")
    answers: List[AssessmentAnswerInputV1] = Field(
        ..., min_length=1, max_length=200, description="Student-selected question answers"
    )
    content_id: Optional[str] = Field(default=None, description="Optional associated learning content ID")
    idempotency_key: Optional[str] = Field(
        default=None,
        max_length=128,
        description="Optional client-supplied idempotency key to prevent duplicate submissions",
    )

    @model_validator(mode="after")
    def validate_unique_question_ids(self) -> "AssessmentSubmitRequestV1":
        seen = set()
        for ans in self.answers:
            qid = ans.question_id.strip()
            if not qid:
                raise ValueError("question_id cannot be blank.")
            if qid in seen:
                raise ValueError(f"Duplicate answer for question_id '{qid}'.")
            seen.add(qid)
        return self


class AssessmentRecordV1(BaseModel):
    """Persisted assessment record and resulting deterministic mastery update."""

    assessment_id: int = Field(..., description="Unique assessment record ID")
    student_id: str = Field(..., description="Student identifier")
    topic_id: str = Field(..., description="Topic identifier")
    topic_name: str = Field(..., description="Topic name")
    content_id: Optional[str] = Field(default=None, description="Optional content identifier")
    questions_attempted: int = Field(..., ge=1, description="Questions attempted")
    questions_correct: int = Field(..., ge=0, description="Questions answered correctly")
    assessment_score: float = Field(..., ge=0.0, le=100.0, description="Score for this assessment (0-100)")
    previous_mastery_score: Optional[float] = Field(default=None, description="Mastery score before submission")
    updated_mastery_score: float = Field(..., ge=0.0, le=100.0, description="Updated SQLite mastery score")
    previous_mastery_level: Optional[str] = Field(default=None, description="Mastery level before submission")
    updated_mastery_level: str = Field(..., description="Updated mastery level (weakness, developing, mastery)")
    idempotency_key: Optional[str] = Field(default=None, description="Idempotency key if supplied")
    submitted_at: str = Field(..., description="UTC ISO-8601 submission timestamp")
    duplicate: bool = Field(default=False, description="True if returned from an idempotent replay")
    question_results: List[AssessmentQuestionResultV1] = Field(
        default_factory=list, description="Server-graded per-question breakdown and explanations"
    )


class AssessmentListResponseV1(BaseModel):
    """Paginated response contract for GET /api/v1/students/{student_id}/assessments."""

    student_id: str = Field(..., description="Target student identifier")
    total: int = Field(..., ge=0, description="Total assessments recorded")
    limit: int = Field(..., ge=1, description="Page size limit")
    offset: int = Field(..., ge=0, description="Pagination offset")
    assessments: List[AssessmentRecordV1] = Field(default_factory=list, description="Assessment history")


class StreakDayItemV1(BaseModel):
    """Daily learning activity status for a single calendar date in the student's timezone."""

    date: str = Field(..., description="Local calendar date (YYYY-MM-DD)")
    day_label: str = Field(..., description="Short weekday label (e.g. Mon, Tue)")
    active: bool = Field(..., description="True when qualifying learning activity occurred on this date")
    is_today: bool = Field(..., description="True when this date is today in the student's timezone")


class StudentStreakResponseV1(BaseModel):
    """Persistent, timezone-aware learning streak summary for a student."""

    student_id: str = Field(..., description="Target student identifier")
    current_streak: int = Field(..., ge=0, description="Current consecutive qualifying activity days")
    longest_streak: int = Field(..., ge=0, description="Longest recorded consecutive qualifying activity days")
    completed_today: bool = Field(..., description="Whether qualifying activity was completed today")
    active_days_last_7: int = Field(..., ge=0, le=7, description="Number of active days in the trailing 7-day window")
    total_active_days: int = Field(..., ge=0, description="Total distinct calendar days with qualifying activity")
    timezone: str = Field(..., description="Timezone label used for local day boundaries")
    qualifying_activities: List[str] = Field(
        default_factory=list,
        description="Activity types that count toward daily streak completion",
    )
    last_7_days: List[StreakDayItemV1] = Field(
        default_factory=list,
        description="Ordered 7-day activity breakdown ending today",
    )
    motivational_message: str = Field(..., description="Concise motivational message based on current streak")

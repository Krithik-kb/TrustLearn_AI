/**
 * TypeScript type definitions matching TrustLearn FastAPI backend Pydantic schemas.
 */

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface StudentProfile {
  student_id: string;
  name: string;
  course: string;
  semester: number;
  overall_score: number;
  learning_preference: string;
  time_available_minutes: number;
  programming_experience: string;
}

export interface RecommendationFactors {
  topic_relevance: number;
  difficulty_fit: number;
  prerequisite_relevance: number;
  time_fit: number;
  preference_match: number;
  semantic_similarity?: number;
}

export interface RecommendationItem {
  content_id: string;
  title: string;
  topic_id: string;
  topic_name: string;
  content_type: string;
  difficulty: string;
  estimated_minutes: number;
  personalization_score: number;
  reason: string;
  factors: RecommendationFactors;
}

export interface StudentProfileSummary {
  primary_weaknesses: string[];
  developing_topics: string[];
  mastered_topics: string[];
}

export interface PersonalizationResponse {
  student_id: string;
  student_name: string;
  profile_summary: StudentProfileSummary;
  total_candidates_evaluated: number;
  recommendations: RecommendationItem[];
}

export interface EvidenceItem {
  evidence_id: string;
  topic_id: string;
  claim: string;
  evidence_text: string;
  source_name: string;
  source_url: string;
  source_type: string;
  source_authority: string;
  relevance_score: number;
}

export interface ClaimTrustResult {
  claim: string;
  predicted_label: string;
  trust_score: number;
  evidence_support: number;
  evidence_relevance: number;
  source_authority: number;
  verification_consistency: number;
  contradiction_penalty: number;
  explanation: string;
  evidence?: EvidenceItem[] | null;
}

export interface TrustSignalSummary {
  score: number;
  status: string;
  evidence_coverage: number;
  claims_evaluated: number;
  claim_results: ClaimTrustResult[];
  explanation: string;
}

export interface ContentTrustResult {
  content_id?: string;
  title?: string;
  trust_score: number;
  trust_status: string;
  evidence_coverage: number;
  claims_evaluated: number;
  claim_results: ClaimTrustResult[];
  explanation: string;
  limitations?: string[];
}

export interface PersonalizationSignalSummary {
  score: number;
  factors: RecommendationFactors;
  explanation: string;
}

export interface IntegrationDecision {
  status: string;
  decision_basis: string;
  explanation: string;
}

export interface IntegrationResult {
  student_id: string;
  content_id: string;
  title: string;
  topic_id: string;
  topic_name: string;
  content_type?: string | null;
  personalization: PersonalizationSignalSummary;
  trust: TrustSignalSummary;
  integration: IntegrationDecision;
}

export interface CandidateInput {
  content_id: string;
  claims?: string[];
}

export interface RankingRequest {
  student_id: string;
  candidates: CandidateInput[];
  top_k?: number;
}

export interface RankedResource {
  rank: number;
  content_id: string;
  title: string;
  topic_id: string;
  topic_name: string;
  content_type?: string | null;
  personalization_score: number;
  trust_score: number;
  integration_status: string;
  ranking_score: number;
  safety_penalty_applied: number;
  ranking_reason: string;
  integration_detail: IntegrationResult;
}

export interface RankingResponse {
  student_id: string;
  total_candidates_evaluated: number;
  ranked_resources: RankedResource[];
  ranking_policy_summary: string;
}

/* ==========================================================================
   PS-4 Official V1 Types (Mastery & Recommendations)
   ========================================================================== */

export interface TopicMasteryItem {
  topic_id: string;
  topic_name: string;
  assessment_score: number;
  mastery_level: 'weakness' | 'developing' | 'mastery' | string;
  questions_attempted: number;
  questions_correct: number;
}

export interface MasteryResponse {
  student_id: string;
  student_name: string;
  programming_experience: string;
  learning_preference: string;
  primary_weaknesses: string[];
  developing_topics: string[];
  mastered_topics: string[];
  topic_mastery: TopicMasteryItem[];
}

export interface RecommendationItemV1 {
  content_id: string;
  title: string;
  score: number;
  reason: string;
}

export interface RecommendResponseV1 {
  student_id: string;
  generated_at: string;
  recommendations: RecommendationItemV1[];
}

export interface StudentGoalV1 {
  goal_id: number;
  student_id: string;
  topic_id: string;
  topic_name: string;
  target_score: number;
  status: 'active' | 'completed' | 'cancelled';
  created_at: string;
  updated_at: string;
}

export interface StudentGoalListResponseV1 {
  student_id: string;
  goals: StudentGoalV1[];
}

export interface StudentGoalUpsertRequestV1 {
  topic_id: string;
  target_score: number;
}

export interface RecommendationHistoryItemV1 {
  recommendation_id: number;
  student_id: string;
  generated_at: string;
  context_topic_id?: string | null;
  top_k: number;
  recommendations: RecommendationItemV1[];
}

export interface RecommendationHistoryResponseV1 {
  student_id: string;
  total: number;
  limit: number;
  offset: number;
  items: RecommendationHistoryItemV1[];
}

/* ==========================================================================
   PS-2 Official V1 Types (Hallucination Detection & Verification)
   ========================================================================== */

export type EvidenceItemV1 = EvidenceItem;

export interface FlaggedSpanV1 {
  text: string;
  start: number;
  end: number;
  label: string;
  reason: string;
  explanation: string;
  location?: string | null;
  evidence: EvidenceItemV1[];
}

export interface VerifyRequestV1 {
  response_text: string;
  source_context?: string;
}

export interface ClaimDetailV1 {
  text: string;
  start: number;
  end: number;
  label: string;
  epistemic_type?: string;
  citation_issues?: string[];
  explanation: string;
  location?: string | null;
  evidence: EvidenceItemV1[];
}

export interface VerifyResponseV1 {
  reliability_score: number;
  hallucination_probability: number;
  confidence: number;
  factual_consistency: number;
  source_credibility: number;
  verdict: string;
  flagged_spans: FlaggedSpanV1[];
  claim_details?: ClaimDetailV1[];
  claims_evaluated: number;
  issues: string[];
  correction_recommendations: string[];
  explanation: string;
  filename?: string;
  file_type?: string;
  segment_count?: number;
  fetched_url?: string;
  page_title?: string | null;
  extracted_characters?: number;
}

export interface RevisionComparisonV1 {
  trust_score_delta: number;
  verdict_changed: boolean;
  original_verdict: string;
  revised_verdict: string;
  flagged_claim_count_before: number;
  flagged_claim_count_after: number;
  unresolved_issue_count_before: number;
  unresolved_issue_count_after: number;
  evidence_coverage_delta: number;
  factual_correctness_delta: number;
  improved: boolean;
  guidance: string[];
}

export interface VerificationRevisionRequestV1 {
  original_response_text: string;
  revised_response_text: string;
  source_context?: string;
  chain_id?: string;
  parent_revision_id?: string;
}

export interface VerificationRevisionResponseV1 {
  revision_id: string;
  chain_id: string;
  owner_token?: string | null;
  expires_at?: string | null;
  parent_revision_id?: string | null;
  original_response_text: string;
  revised_response_text: string;
  source_context?: string | null;
  original_verification: VerifyResponseV1;
  revised_verification: VerifyResponseV1;
  comparison: RevisionComparisonV1;
  created_at: string;
}

export interface StudentSummaryV1 {
  student_id: string;
  name: string;
  course: string;
  semester: number;
  overall_score: number;
  learning_preference: string;
  time_available_minutes: number;
  programming_experience: string;
  synthetic: boolean;
}

export interface StudentListResponseV1 {
  total: number;
  limit: number;
  offset: number;
  students: StudentSummaryV1[];
}

export interface ContentItemV1 {
  content_id: string;
  title: string;
  topic_id: string;
  topic_name: string;
  subject: string;
  content_type: string;
  difficulty: string;
  estimated_minutes: number;
  description: string;
  learning_objective: string;
  source_type: string;
  source_name: string;
  source_url: string;
  synthetic: boolean;
}

export interface ContentListResponseV1 {
  total: number;
  limit: number;
  offset: number;
  items: ContentItemV1[];
}

export type ProgressStatus = 'not_started' | 'in_progress' | 'completed';

export type EngagementEventType =
  | 'content_viewed'
  | 'content_started'
  | 'content_completed'
  | 'bookmark_added'
  | 'quiz_attempted'
  | 'recommendation_clicked';

export interface ProgressUpsertRequestV1 {
  status: ProgressStatus;
  progress_percent: number;
  time_spent_minutes?: number;
}

export interface ProgressPatchRequestV1 {
  status?: ProgressStatus;
  progress_percent?: number;
  time_spent_minutes?: number;
}

export interface LearningProgressItemV1 {
  progress_id: number;
  student_id: string;
  content_id: string;
  content_title: string;
  topic_id: string;
  topic_name: string;
  status: ProgressStatus;
  progress_percent: number;
  time_spent_minutes: number;
  last_accessed_at?: string | null;
  updated_at: string;
  completed_at?: string | null;
}

export interface LearningProgressListResponseV1 {
  student_id: string;
  total: number;
  limit: number;
  offset: number;
  items: LearningProgressItemV1[];
}

export interface EngagementEventCreateRequestV1 {
  event_type: EngagementEventType;
  content_id?: string | null;
  duration_seconds?: number;
  metadata?: Record<string, unknown>;
}

export interface EngagementEventItemV1 {
  event_id: number;
  student_id: string;
  content_id?: string | null;
  topic_id?: string | null;
  event_type: EngagementEventType;
  duration_seconds: number;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface EngagementEventListResponseV1 {
  student_id: string;
  total: number;
  limit: number;
  offset: number;
  events: EngagementEventItemV1[];
}

export type UserRole = 'student' | 'admin';

export interface AuthenticatedUserV1 {
  user_id: number;
  username: string;
  email: string;
  role: UserRole;
  student_id?: string | null;
}

export interface AuthSessionResponseV1 {
  user: AuthenticatedUserV1;
  csrf_token: string;
  expires_at: string;
}

export interface LoginRequestV1 {
  username: string;
  password: string;
}

export interface LogoutResponseV1 {
  status: string;
  message: string;
}

export type QuestionOptionKey = 'A' | 'B' | 'C' | 'D';

export interface TopicQuestionItemV1 {
  question_id: string;
  topic_id: string;
  question_text: string;
  options: Record<QuestionOptionKey, string>;
  difficulty: string;
  synthetic: boolean;
  source_note: string;
}

export interface TopicQuestionsResponseV1 {
  topic_id: string;
  topic_name: string;
  total: number;
  questions: TopicQuestionItemV1[];
}

export interface AssessmentAnswerInputV1 {
  question_id: string;
  selected_option: QuestionOptionKey;
}

export interface AssessmentQuestionResultV1 {
  question_id: string;
  question_text: string;
  selected_option: string;
  correct_option: string;
  is_correct: boolean;
  explanation: string;
}

export interface AssessmentSubmitRequestV1 {
  topic_id: string;
  answers: AssessmentAnswerInputV1[];
  content_id?: string | null;
  idempotency_key?: string | null;
}

export interface AssessmentRecordV1 {
  assessment_id: number;
  student_id: string;
  topic_id: string;
  topic_name: string;
  content_id?: string | null;
  questions_attempted: number;
  questions_correct: number;
  assessment_score: number;
  previous_mastery_score?: number | null;
  updated_mastery_score: number;
  previous_mastery_level?: string | null;
  updated_mastery_level: string;
  idempotency_key?: string | null;
  submitted_at: string;
  duplicate: boolean;
  question_results?: AssessmentQuestionResultV1[];
}

export interface AssessmentListResponseV1 {
  student_id: string;
  total: number;
  limit: number;
  offset: number;
  assessments: AssessmentRecordV1[];
}

export type TutorIntent = 'explanation' | 'example' | 'hint' | 'practice';

export interface TutorSourceItemV1 {
  kind: string;
  id: string;
  title: string;
  source_name: string;
  source_url?: string;
  authority?: string;
  relevance_score?: number;
  synthetic?: boolean;
}

export interface PreDeliveryVerifyResponseV1 extends VerifyResponseV1 {
  request_id: string;
  source_system: string;
  content_key: string;
  version: number;
  release_decision: 'RELEASE' | 'REVIEW' | 'BLOCK';
  released: boolean;
  regeneration_requested: boolean;
  created_at: string;
  duplicate?: boolean;
}

export interface TutorMessageItemV1 {
  message_id: number;
  student_id: string;
  role: 'student' | 'tutor';
  message_text: string;
  topic_id?: string | null;
  intent: string;
  verification_request_id?: string | null;
  release_decision?: 'RELEASE' | 'REVIEW' | 'BLOCK' | null;
  released: boolean;
  verification_report?: PreDeliveryVerifyResponseV1 | null;
  sources: TutorSourceItemV1[];
  created_at: string;
}

export interface TutorMessageRequestV1 {
  message: string;
  topic_id?: string | null;
  intent?: TutorIntent;
  idempotency_key?: string | null;
}

export interface TutorPersonalizationSummaryV1 {
  student_id: string;
  student_name: string;
  query_category: 'navigation_help' | 'learning_content' | 'personalized_guidance';
  resolved_topic_id?: string | null;
  resolved_topic_name?: string | null;
  weak_topics: string[];
  mode: string;
}

export interface TutorMessageResponseV1 {
  student_message: TutorMessageItemV1;
  tutor_message: TutorMessageItemV1;
  personalization_summary: TutorPersonalizationSummaryV1;
}

export interface TutorHistoryResponseV1 {
  student_id: string;
  total: number;
  limit: number;
  offset: number;
  messages: TutorMessageItemV1[];
}

export interface StreakDayItemV1 {
  date: string;
  day_label: string;
  active: boolean;
  is_today: boolean;
}

export interface StudentStreakResponseV1 {
  student_id: string;
  current_streak: number;
  longest_streak: number;
  completed_today: boolean;
  active_days_last_7: number;
  total_active_days: number;
  timezone: string;
  qualifying_activities: string[];
  last_7_days: StreakDayItemV1[];
  motivational_message: string;
}


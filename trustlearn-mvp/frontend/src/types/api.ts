/**
 * TypeScript type definitions matching TrustLearn FastAPI backend Pydantic schemas.
 */

export interface HealthResponse {
  status: string;
  version: string;
  system: string;
  datasets_loaded: Record<string, number>;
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

/* ==========================================================================
   PS-2 Official V1 Types (Hallucination Detection & Verification)
   ========================================================================== */

export interface EvidenceItemV1 {
  evidence_id?: string;
  text: string;
  source_type?: string;
  source_name?: string;
  source_url?: string;
  authority_score?: number;
  relevance_score?: number;
}

export interface FlaggedSpanV1 {
  text: string;
  start: number;
  end: number;
  label: string;
  reason: string;
  explanation: string;
  evidence: EvidenceItemV1[];
}

export interface VerifyRequestV1 {
  response_text: string;
  source_context?: string;
}

export interface VerifyResponseV1 {
  reliability_score: number;
  hallucination_probability: number;
  confidence: number;
  factual_consistency: number;
  source_credibility: number;
  verdict: string;
  flagged_spans: FlaggedSpanV1[];
  claims_evaluated: number;
  issues: string[];
  correction_recommendations: string[];
  explanation: string;
}


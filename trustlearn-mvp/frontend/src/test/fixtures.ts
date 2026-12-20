import type {
  ClaimTrustResult,
  EvidenceItem,
  RankedResource,
  RankingResponse,
  VerifyResponseV1,
} from '../types/api';

export function makeEvidence(overrides: Partial<EvidenceItem> = {}): EvidenceItem {
  return {
    evidence_id: 'EV_001',
    topic_id: 'TOPIC_007',
    claim: 'A stack operates on a Last-In-First-Out (LIFO) order.',
    evidence_text: 'A stack is a linear data structure following the Last-In-First-Out (LIFO) principle.',
    source_name: 'Wikipedia',
    source_url: 'https://en.wikipedia.org/wiki/Stack_(abstract_data_type)',
    source_type: 'encyclopedia',
    source_authority: 'high',
    relevance_score: 0.94,
    ...overrides,
  };
}

export function makeClaimResult(overrides: Partial<ClaimTrustResult> = {}): ClaimTrustResult {
  return {
    claim: 'A stack operates on a Last-In-First-Out (LIFO) order.',
    predicted_label: 'SUPPORTED',
    trust_score: 95.0,
    evidence_support: 0.96,
    evidence_relevance: 0.94,
    source_authority: 0.9,
    verification_consistency: 0.95,
    contradiction_penalty: 0.0,
    explanation: 'Claim directly supported by reference evidence on LIFO stacks.',
    evidence: [makeEvidence()],
    ...overrides,
  };
}

export function makeRankedResource(overrides: Partial<RankedResource> = {}): RankedResource {
  const rank = overrides.rank ?? 1;
  const contentId = overrides.content_id ?? 'CNT_002';
  const title = overrides.title ?? 'Wikipedia Entry: Stack (Abstract Data Type)';
  const topicId = overrides.topic_id ?? 'TOPIC_007';
  const topicName = overrides.topic_name ?? 'Stacks';
  const contentType = overrides.content_type !== undefined ? overrides.content_type : 'article';
  const pScore = overrides.personalization_score ?? 0.92;
  const tScore = overrides.trust_score ?? 95.0;
  const status = overrides.integration_status ?? 'READY';
  const penalty = overrides.safety_penalty_applied ?? 0.0;
  const baseScore = Number((0.5 * pScore + 0.5 * (tScore / 100)).toFixed(4));
  const rankingScore = overrides.ranking_score ?? Number(Math.max(0, baseScore - penalty).toFixed(4));

  return {
    rank,
    content_id: contentId,
    title,
    topic_id: topicId,
    topic_name: topicName,
    content_type: contentType,
    personalization_score: pScore,
    trust_score: tScore,
    integration_status: status,
    ranking_score: rankingScore,
    safety_penalty_applied: penalty,
    ranking_reason:
      overrides.ranking_reason ??
      `Rank #${rank} recommendation for ${title} based on PS-4 fit and PS-2 TrustScore.`,
    integration_detail: overrides.integration_detail ?? {
      student_id: 'STU_001',
      content_id: contentId,
      title,
      topic_id: topicId,
      topic_name: topicName,
      content_type: contentType,
      personalization: {
        score: pScore,
        factors: {
          topic_relevance: 0.95,
          difficulty_fit: 0.9,
          prerequisite_relevance: 0.85,
          time_fit: 1.0,
          preference_match: 0.8,
          semantic_similarity: 0.84,
        },
        explanation: `Targeted fit for ${topicName} aligned with student mastery gaps.`,
      },
      trust: {
        score: tScore,
        status: status === 'CLAIM_DATA_UNAVAILABLE' ? 'CLAIM_DATA_UNAVAILABLE' : 'HIGH_TRUST',
        evidence_coverage: status === 'CLAIM_DATA_UNAVAILABLE' ? 0 : 1.0,
        claims_evaluated: status === 'CLAIM_DATA_UNAVAILABLE' ? 0 : 1,
        claim_results: status === 'CLAIM_DATA_UNAVAILABLE' ? [] : [makeClaimResult()],
        explanation: `Verified TrustScore summary for ${title}.`,
      },
      integration: {
        status,
        decision_basis: `High Personalization (${pScore.toFixed(4)}) + High Trust (${tScore.toFixed(1)}/100).`,
        explanation: `Content ${contentId} evaluated with integration state ${status}.`,
      },
    },
  };
}

export function makeAllFormatRankingResponse(): RankingResponse {
  const article = makeRankedResource({
    rank: 1,
    content_id: 'CNT_002',
    title: 'Stack LIFO Article',
    topic_id: 'TOPIC_007',
    topic_name: 'Stacks',
    content_type: 'article',
    personalization_score: 0.92,
    trust_score: 96.0,
    integration_status: 'READY',
    ranking_score: 0.94,
    ranking_reason: 'Article ranked #1 for weak Stacks topic.',
  });

  const tutorial = makeRankedResource({
    rank: 2,
    content_id: 'CNT_004',
    title: 'Binary Search Interactive Tutorial',
    topic_id: 'TOPIC_003',
    topic_name: 'Searching',
    content_type: 'tutorial',
    personalization_score: 0.88,
    trust_score: 91.0,
    integration_status: 'READY',
    ranking_score: 0.895,
    ranking_reason: 'Tutorial ranked #2 with strong prerequisite alignment.',
  });

  const practice = makeRankedResource({
    rank: 3,
    content_id: 'CNT_026',
    title: 'Hashing Hands-On Practice',
    topic_id: 'TOPIC_005',
    topic_name: 'Hashing',
    content_type: 'practice',
    personalization_score: 0.82,
    trust_score: 78.0,
    integration_status: 'READY',
    ranking_score: 0.8,
    ranking_reason: 'Practice lab ranked #3 with moderate trust verification.',
    integration_detail: {
      student_id: 'STU_001',
      content_id: 'CNT_026',
      title: 'Hashing Hands-On Practice',
      topic_id: 'TOPIC_005',
      topic_name: 'Hashing',
      content_type: 'practice',
      personalization: {
        score: 0.82,
        factors: {
          topic_relevance: 0.85,
          difficulty_fit: 0.8,
          prerequisite_relevance: 0.8,
          time_fit: 0.8,
          preference_match: 0.85,
        },
        explanation: 'Practice resource targets student Hashing weakness.',
      },
      trust: {
        score: 78.0,
        status: 'MODERATE_TRUST',
        evidence_coverage: 1.0,
        claims_evaluated: 1,
        claim_results: [
          makeClaimResult({
            claim: 'Hash tables provide O(1) average lookup.',
            trust_score: 78.0,
          }),
        ],
        explanation: 'Supported by reference hashing definition.',
      },
      integration: {
        status: 'READY',
        decision_basis: 'High Personalization (0.8200) + Moderate Trust (78.0/100).',
        explanation: 'Suitable practice material for Hashing.',
      },
    },
  });

  const quiz = makeRankedResource({
    rank: 4,
    content_id: 'CNT_011',
    title: 'Arrays Comprehensive Quiz',
    topic_id: 'TOPIC_001',
    topic_name: 'Arrays',
    content_type: 'quiz',
    personalization_score: 0.55,
    trust_score: 0.0,
    integration_status: 'CLAIM_DATA_UNAVAILABLE',
    ranking_score: 0.125,
    safety_penalty_applied: 0.15,
    ranking_reason: 'Quiz has no claims provided; uncertainty penalty applied.',
  });

  const video = makeRankedResource({
    rank: 5,
    content_id: 'CNT_036',
    title: 'Stacks Contradicted Video Lecture',
    topic_id: 'TOPIC_007',
    topic_name: 'Stacks',
    content_type: 'video',
    personalization_score: 0.85,
    trust_score: 12.0,
    integration_status: 'CONTRADICTION_WARNING',
    ranking_score: 0.0,
    safety_penalty_applied: 0.8,
    ranking_reason: 'Contradiction warning: video incorrectly describes stack order as FIFO.',
    integration_detail: {
      student_id: 'STU_001',
      content_id: 'CNT_036',
      title: 'Stacks Contradicted Video Lecture',
      topic_id: 'TOPIC_007',
      topic_name: 'Stacks',
      content_type: 'video',
      personalization: {
        score: 0.85,
        factors: {
          topic_relevance: 0.9,
          difficulty_fit: 0.85,
          prerequisite_relevance: 0.8,
          time_fit: 0.9,
          preference_match: 0.75,
        },
        explanation: 'Topic fits student profile but contains contradicting claim.',
      },
      trust: {
        score: 12.0,
        status: 'VERY_LOW_TRUST',
        evidence_coverage: 1.0,
        claims_evaluated: 1,
        claim_results: [
          makeClaimResult({
            claim: 'A stack removes elements in First-In-First-Out order.',
            predicted_label: 'CONTRADICTED',
            trust_score: 12.0,
            evidence_support: 0.1,
            evidence_relevance: 0.9,
            source_authority: 0.9,
            verification_consistency: 0.1,
            contradiction_penalty: 45.0,
            explanation: 'Contradicted by LIFO reference corpus.',
          }),
        ],
        explanation: 'Critical factual contradiction found.',
      },
      integration: {
        status: 'CONTRADICTION_WARNING',
        decision_basis: 'Critical Warning: Contradicted claim detected (TrustScore: 12.0/100).',
        explanation: 'Personalization MUST NOT override contradiction warnings.',
      },
    },
  });

  return {
    student_id: 'STU_001',
    total_candidates_evaluated: 5,
    ranked_resources: [article, tutorial, practice, quiz, video],
    ranking_policy_summary:
      'Deterministic Safety-First Ranking Policy: Base Score = 0.50 * Personalization + 0.50 * (TrustScore / 100).',
  };
}

export function makeVerifyResponse(overrides: Partial<VerifyResponseV1> = {}): VerifyResponseV1 {
  return {
    reliability_score: 96.4,
    hallucination_probability: 0.02,
    confidence: 0.92,
    factual_consistency: 1.0,
    source_credibility: 0.9,
    verdict: 'trustworthy',
    flagged_spans: [],
    claims_evaluated: 1,
    issues: [],
    correction_recommendations: [],
    explanation:
      "Evaluated 1 claim span(s). Verdict: 'trustworthy' (Reliability Score: 96.4/100, Estimated Hallucination Risk: 0.0200).",
    ...overrides,
  };
}

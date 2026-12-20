/**
 * Centralized API Integration Service for TrustLearn FastAPI backend.
 * Uses HttpOnly session cookies (credentials: 'include') and in-memory CSRF tokens.
 */

import type {
  AssessmentListResponseV1,
  AssessmentRecordV1,
  AssessmentSubmitRequestV1,
  AuthSessionResponseV1,
  ContentListResponseV1,
  ContentTrustResult,
  EngagementEventCreateRequestV1,
  EngagementEventItemV1,
  EngagementEventListResponseV1,
  EngagementEventType,
  HealthResponse,
  IntegrationResult,
  LearningProgressItemV1,
  LearningProgressListResponseV1,
  LoginRequestV1,
  LogoutResponseV1,
  MasteryResponse,
  PersonalizationResponse,
  ProgressPatchRequestV1,
  ProgressStatus,
  ProgressUpsertRequestV1,
  RankingRequest,
  RankingResponse,
  RecommendResponseV1,
  StudentListResponseV1,
  StudentStreakResponseV1,
  TopicQuestionsResponseV1,
  TutorHistoryResponseV1,
  TutorMessageRequestV1,
  TutorMessageResponseV1,
  VerifyRequestV1,
  VerifyResponseV1,
  VerificationRevisionRequestV1,
  VerificationRevisionResponseV1,
} from '../types/api';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? 'http://localhost:8000' : '');

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

let inMemoryCsrfToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setAuthCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function getAuthCsrfToken(): string | null {
  return inMemoryCsrfToken;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
    this.name = 'ApiError';
  }
}

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  if (body && typeof body.detail === 'string' && body.detail.trim()) {
    return body.detail;
  }
  return `${fallback} (${res.status})`;
}

async function apiRequest<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    withCredentials?: boolean;
    requiresAuth?: boolean;
    requiresCsrf?: boolean;
    revisionOwnerToken?: string;
    networkErrorMessage: string;
    httpErrorPrefix: string;
  }
): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers: Record<string, string> = {};
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (
    options.requiresCsrf &&
    inMemoryCsrfToken &&
    ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)
  ) {
    headers['X-CSRF-Token'] = inMemoryCsrfToken;
  }
  if (options.revisionOwnerToken) {
    headers['X-Revision-Owner-Token'] = options.revisionOwnerToken;
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: Object.keys(headers).length > 0 ? headers : undefined,
      credentials: options.withCredentials ? 'include' : undefined,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(options.networkErrorMessage, 0);
  }

  if (res.status === 401 && options.requiresAuth) {
    inMemoryCsrfToken = null;
    unauthorizedHandler?.();
  }

  if (!res.ok) {
    const detail = await parseErrorDetail(res, options.httpErrorPrefix);
    throw new ApiError(detail, res.status);
  }

  return (await res.json()) as T;
}

/**
 * Auth: POST /api/v1/auth/login
 */
export async function loginAuth(payload: LoginRequestV1): Promise<AuthSessionResponseV1> {
  return apiRequest<AuthSessionResponseV1>('/api/v1/auth/login', {
    method: 'POST',
    body: payload,
    withCredentials: true,
    requiresAuth: false,
    requiresCsrf: false,
    networkErrorMessage: 'Unable to reach TrustLearn authentication service.',
    httpErrorPrefix: 'Login failed',
  });
}

/**
 * Auth: GET /api/v1/auth/me
 */
export async function fetchAuthMe(): Promise<AuthSessionResponseV1> {
  return apiRequest<AuthSessionResponseV1>('/api/v1/auth/me', {
    method: 'GET',
    withCredentials: true,
    requiresAuth: false,
    requiresCsrf: false,
    networkErrorMessage: 'Unable to verify active session.',
    httpErrorPrefix: 'Session check failed',
  });
}

/**
 * Auth: POST /api/v1/auth/logout
 */
export async function logoutAuth(): Promise<LogoutResponseV1> {
  return apiRequest<LogoutResponseV1>('/api/v1/auth/logout', {
    method: 'POST',
    withCredentials: true,
    requiresAuth: false,
    requiresCsrf: true,
    networkErrorMessage: 'Unable to reach logout endpoint.',
    httpErrorPrefix: 'Logout failed',
  });
}

/**
 * Checks system health and backend connectivity.
 */
export async function checkHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>('/health', {
    method: 'GET',
    networkErrorMessage: 'Local AI Engine is offline or unreachable.',
    httpErrorPrefix: 'Health check failed',
  });
}

/**
 * Executes multi-resource candidate ranking via POST /rank endpoint.
 */
export async function fetchRankings(request: RankingRequest): Promise<RankingResponse> {
  return apiRequest<RankingResponse>('/rank', {
    method: 'POST',
    body: request,
    withCredentials: true,
    requiresAuth: true,
    requiresCsrf: true,
    networkErrorMessage: 'Failed to connect to TrustLearn Ranking Engine.',
    httpErrorPrefix: 'Ranking request failed',
  });
}

/**
 * Fetches PS-4 personalized recommendations for a student via GET /recommendations/{student_id}.
 */
export async function fetchPersonalization(studentId: string): Promise<PersonalizationResponse> {
  return apiRequest<PersonalizationResponse>(
    `/recommendations/${encodeURIComponent(studentId)}`,
    {
      method: 'GET',
      withCredentials: true,
      networkErrorMessage: 'Failed to connect to Personalization Engine.',
      httpErrorPrefix: 'Personalization request failed',
    }
  );
}

/**
 * Evaluates single candidate content across PS-4 and PS-2 via POST /integrate.
 */
export async function fetchIntegration(payload: {
  student_id: string;
  content_id: string;
  claims?: string[];
}): Promise<IntegrationResult> {
  return apiRequest<IntegrationResult>('/integrate', {
    method: 'POST',
    body: payload,
    withCredentials: true,
    networkErrorMessage: 'Failed to connect to Integration Layer.',
    httpErrorPrefix: 'Integration request failed',
  });
}

/**
 * Calculates TrustScore for content and claims via POST /trustscore.
 */
export async function fetchTrustScore(payload: {
  content_id?: string;
  claims?: string[];
  topic_id?: string;
}): Promise<ContentTrustResult> {
  return apiRequest<ContentTrustResult>('/trustscore', {
    method: 'POST',
    body: payload,
    networkErrorMessage: 'Failed to connect to TrustScore Engine.',
    httpErrorPrefix: 'TrustScore request failed',
  });
}

/**
 * PS-4: Official GET /api/v1/students/{student_id}/mastery (authenticated)
 */
export async function fetchStudentMastery(studentId: string): Promise<MasteryResponse> {
  return apiRequest<MasteryResponse>(
    `/api/v1/students/${encodeURIComponent(studentId)}/mastery`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Student Mastery Engine.',
      httpErrorPrefix: 'Mastery fetch failed',
    }
  );
}

/**
 * PS-2: Official POST /api/v1/verify (public fact verification)
 */
export async function verifyClaimV1(payload: VerifyRequestV1): Promise<VerifyResponseV1> {
  return apiRequest<VerifyResponseV1>('/api/v1/verify', {
    method: 'POST',
    body: payload,
    networkErrorMessage: 'Failed to connect to PS-2 Verification Engine.',
    httpErrorPrefix: 'Verification request failed',
  });
}

/**
 * PS-2 correction: re-verify a revised response and preserve both audit versions.
 */
export async function submitVerificationRevisionV1(
  payload: VerificationRevisionRequestV1,
  ownerToken?: string
): Promise<VerificationRevisionResponseV1> {
  return apiRequest<VerificationRevisionResponseV1>('/api/v1/verify/revision', {
    method: 'POST',
    body: payload,
    revisionOwnerToken: ownerToken,
    networkErrorMessage: 'Failed to connect to PS-2 Revision Verification API.',
    httpErrorPrefix: 'Revision verification failed',
  });
}

export async function fetchVerificationRevisionV1(
  revisionId: string,
  ownerToken: string
): Promise<VerificationRevisionResponseV1> {
  return apiRequest<VerificationRevisionResponseV1>(
    `/api/v1/verify/revision/${encodeURIComponent(revisionId)}`,
    {
      method: 'GET',
      revisionOwnerToken: ownerToken,
      networkErrorMessage: 'Failed to connect to PS-2 Revision Audit API.',
      httpErrorPrefix: 'Revision audit fetch failed',
    }
  );
}

export async function deleteVerificationRevisionChainV1(
  chainId: string,
  ownerToken: string
): Promise<{ chain_id: string; deleted: boolean; revision_count: number }> {
  return apiRequest<{ chain_id: string; deleted: boolean; revision_count: number }>(
    `/api/v1/verify/revision/chain/${encodeURIComponent(chainId)}`,
    {
      method: 'DELETE',
      revisionOwnerToken: ownerToken,
      networkErrorMessage: 'Failed to connect to PS-2 Revision Deletion API.',
      httpErrorPrefix: 'Revision deletion failed',
    }
  );
}

/**
 * PS-2: Document verification via POST /api/v1/verify/document (PDF, DOCX, TXT)
 */
export async function verifyDocumentV1(
  file: File,
  sourceContext?: string
): Promise<VerifyResponseV1> {
  const formData = new FormData();
  formData.append('file', file);
  if (sourceContext && sourceContext.trim()) {
    formData.append('source_context', sourceContext.trim());
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}/api/v1/verify/document`, {
      method: 'POST',
      body: formData,
      credentials: 'include',
    });
  } catch {
    throw new Error('Failed to connect to Document Verification API.');
  }

  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Document verification failed'));
  }
  return (await res.json()) as VerifyResponseV1;
}

/**
 * PS-2: Safe external educational URL verification via POST /api/v1/verify/url
 */
export async function verifyUrlV1(payload: {
  url: string;
  source_context?: string;
}): Promise<VerifyResponseV1> {
  return apiRequest<VerifyResponseV1>('/api/v1/verify/url', {
    method: 'POST',
    body: payload,
    networkErrorMessage: 'Failed to connect to External URL Verification API.',
    httpErrorPrefix: 'URL verification failed',
  });
}

/**
 * PS-4: Official POST /api/v1/recommend (authenticated + CSRF)
 */
export async function fetchRecommendationsV1(
  studentId: string,
  topK: number = 5,
  currentTopic?: string
): Promise<RecommendResponseV1> {
  return apiRequest<RecommendResponseV1>('/api/v1/recommend', {
    method: 'POST',
    body: {
      student_id: studentId,
      top_k: topK,
      context: currentTopic ? { current_topic: currentTopic } : undefined,
    },
    withCredentials: true,
    requiresAuth: true,
    requiresCsrf: true,
    networkErrorMessage: 'Failed to connect to Recommendation Engine.',
    httpErrorPrefix: 'Recommendation request failed',
  });
}

export async function fetchStudentGoals(
  studentId: string
): Promise<import('../types/api').StudentGoalListResponseV1> {
  return apiRequest<import('../types/api').StudentGoalListResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/goals`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Student Goals API.',
      httpErrorPrefix: 'Goal fetch failed',
    }
  );
}

export async function upsertStudentGoal(
  studentId: string,
  payload: import('../types/api').StudentGoalUpsertRequestV1
): Promise<import('../types/api').StudentGoalListResponseV1> {
  return apiRequest<import('../types/api').StudentGoalListResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/goals`,
    {
      method: 'PUT',
      body: payload,
      withCredentials: true,
      requiresAuth: true,
      requiresCsrf: true,
      networkErrorMessage: 'Failed to connect to Student Goals API.',
      httpErrorPrefix: 'Goal update failed',
    }
  );
}

export async function fetchRecommendationHistory(
  studentId: string,
  params?: { limit?: number; offset?: number }
): Promise<import('../types/api').RecommendationHistoryResponseV1> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set('limit', String(params.limit));
  if (params?.offset !== undefined) qs.set('offset', String(params.offset));
  const query = qs.toString();
  return apiRequest<import('../types/api').RecommendationHistoryResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/recommendation-history${query ? `?${query}` : ''}`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Recommendation History API.',
      httpErrorPrefix: 'Recommendation history fetch failed',
    }
  );
}

/**
 * Diagnostic ping to GET /api/v1/health or /health with latency measurement
 */
export async function pingBackendHealth(): Promise<{
  status: string;
  latencyMs: number;
  service?: string;
  version?: string;
}> {
  const startTime = performance.now();
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/health`);
    const latencyMs = Math.round(performance.now() - startTime);
    if (!res.ok) {
      const fallback = await fetch(`${API_BASE_URL}/health`);
      const fallbackLatency = Math.round(performance.now() - startTime);
      if (!fallback.ok) throw new ApiError(`Health check status ${fallback.status}`, fallback.status);
      const data = await fallback.json();
      return { status: data.status || 'online', latencyMs: fallbackLatency, version: data.version };
    }
    const data = await res.json();
    return {
      status: data.status || 'healthy',
      latencyMs,
      service: data.service,
      version: data.version,
    };
  } catch {
    throw new ApiError('Backend unreachable', 0);
  }
}

/**
 * List students from GET /api/v1/students (admin-only)
 */
export async function fetchStudents(params?: {
  limit?: number;
  offset?: number;
  search?: string;
}): Promise<StudentListResponseV1> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set('limit', String(params.limit));
  if (params?.offset !== undefined) qs.set('offset', String(params.offset));
  if (params?.search) qs.set('search', params.search);
  const query = qs.toString();
  return apiRequest<StudentListResponseV1>(`/api/v1/students${query ? `?${query}` : ''}`, {
    method: 'GET',
    withCredentials: true,
    requiresAuth: true,
    networkErrorMessage: 'Failed to connect to Student Directory API.',
    httpErrorPrefix: 'Students fetch failed',
  });
}

/**
 * List learning content catalog from GET /api/v1/content (public catalog)
 */
export async function fetchLearningContent(params?: {
  limit?: number;
  offset?: number;
  topic_id?: string;
  content_type?: string;
  difficulty?: string;
  search?: string;
}): Promise<ContentListResponseV1> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set('limit', String(params.limit));
  if (params?.offset !== undefined) qs.set('offset', String(params.offset));
  if (params?.topic_id) qs.set('topic_id', params.topic_id);
  if (params?.content_type) qs.set('content_type', params.content_type);
  if (params?.difficulty) qs.set('difficulty', params.difficulty);
  if (params?.search) qs.set('search', params.search);
  const query = qs.toString();
  return apiRequest<ContentListResponseV1>(`/api/v1/content${query ? `?${query}` : ''}`, {
    method: 'GET',
    networkErrorMessage: 'Failed to connect to Learning Content API.',
    httpErrorPrefix: 'Content catalog fetch failed',
  });
}

/**
 * Fetch student learning progress from GET /api/v1/students/{student_id}/progress (authenticated)
 */
export async function fetchStudentProgress(
  studentId: string,
  params?: { status?: ProgressStatus; limit?: number; offset?: number }
): Promise<LearningProgressListResponseV1> {
  const qs = new URLSearchParams();
  if (params?.status) qs.set('status', params.status);
  if (params?.limit !== undefined) qs.set('limit', String(params.limit));
  if (params?.offset !== undefined) qs.set('offset', String(params.offset));
  const query = qs.toString();
  return apiRequest<LearningProgressListResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/progress${query ? `?${query}` : ''}`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Learning Progress API.',
      httpErrorPrefix: 'Progress fetch failed',
    }
  );
}

/**
 * Create or replace learning progress via PUT /api/v1/students/{student_id}/progress/{content_id}
 */
export async function putStudentProgress(
  studentId: string,
  contentId: string,
  payload: ProgressUpsertRequestV1
): Promise<LearningProgressItemV1> {
  return apiRequest<LearningProgressItemV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/progress/${encodeURIComponent(contentId)}`,
    {
      method: 'PUT',
      body: payload,
      withCredentials: true,
      requiresAuth: true,
      requiresCsrf: true,
      networkErrorMessage: 'Failed to save learning progress.',
      httpErrorPrefix: 'Progress update failed',
    }
  );
}

/**
 * Partially update learning progress via PATCH /api/v1/students/{student_id}/progress/{content_id}
 */
export async function patchStudentProgress(
  studentId: string,
  contentId: string,
  payload: ProgressPatchRequestV1
): Promise<LearningProgressItemV1> {
  return apiRequest<LearningProgressItemV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/progress/${encodeURIComponent(contentId)}`,
    {
      method: 'PATCH',
      body: payload,
      withCredentials: true,
      requiresAuth: true,
      requiresCsrf: true,
      networkErrorMessage: 'Failed to update learning progress.',
      httpErrorPrefix: 'Progress patch failed',
    }
  );
}

/**
 * Fetch student engagement events via GET /api/v1/students/{student_id}/engagement-events
 */
export async function fetchEngagementEvents(
  studentId: string,
  params?: { event_type?: EngagementEventType; limit?: number; offset?: number }
): Promise<EngagementEventListResponseV1> {
  const qs = new URLSearchParams();
  if (params?.event_type) qs.set('event_type', params.event_type);
  if (params?.limit !== undefined) qs.set('limit', String(params.limit));
  if (params?.offset !== undefined) qs.set('offset', String(params.offset));
  const query = qs.toString();
  return apiRequest<EngagementEventListResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/engagement-events${query ? `?${query}` : ''}`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Engagement Events API.',
      httpErrorPrefix: 'Engagement events fetch failed',
    }
  );
}

/**
 * Record an append-only engagement event via POST /api/v1/students/{student_id}/engagement-events
 */
export async function postEngagementEvent(
  studentId: string,
  payload: EngagementEventCreateRequestV1
): Promise<EngagementEventItemV1> {
  return apiRequest<EngagementEventItemV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/engagement-events`,
    {
      method: 'POST',
      body: payload,
      withCredentials: true,
      requiresAuth: true,
      requiresCsrf: true,
      networkErrorMessage: 'Failed to record engagement event.',
      httpErrorPrefix: 'Engagement event failed',
    }
  );
}

/**
 * Fetch assessment questions for a topic (without answer keys) via GET /api/v1/topics/{topic_id}/questions
 */
export async function fetchTopicQuestions(
  topicId: string,
  limit = 10
): Promise<TopicQuestionsResponseV1> {
  return apiRequest<TopicQuestionsResponseV1>(
    `/api/v1/topics/${encodeURIComponent(topicId)}/questions?limit=${encodeURIComponent(String(limit))}`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Topic Questions API.',
      httpErrorPrefix: 'Topic questions fetch failed',
    }
  );
}

/**
 * Submit a student topic assessment via POST /api/v1/students/{student_id}/assessments
 */
export async function submitStudentAssessment(
  studentId: string,
  payload: AssessmentSubmitRequestV1
): Promise<AssessmentRecordV1> {
  return apiRequest<AssessmentRecordV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/assessments`,
    {
      method: 'POST',
      body: payload,
      withCredentials: true,
      requiresAuth: true,
      requiresCsrf: true,
      networkErrorMessage: 'Failed to connect to Assessment Submission API.',
      httpErrorPrefix: 'Assessment submission failed',
    }
  );
}

/**
 * Fetch student assessment history via GET /api/v1/students/{student_id}/assessments
 */
export async function fetchStudentAssessments(
  studentId: string,
  params?: { limit?: number; offset?: number }
): Promise<AssessmentListResponseV1> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set('limit', String(params.limit));
  if (params?.offset !== undefined) qs.set('offset', String(params.offset));
  const query = qs.toString();
  return apiRequest<AssessmentListResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/assessments${query ? `?${query}` : ''}`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Assessment History API.',
      httpErrorPrefix: 'Assessment history fetch failed',
    }
  );
}

/**
 * Fetch persisted AI Assistant conversation history for a student.
 */
export async function fetchTutorMessages(
  studentId: string,
  params?: { limit?: number; offset?: number }
): Promise<TutorHistoryResponseV1> {
  const qs = new URLSearchParams();
  if (params?.limit !== undefined) qs.set('limit', String(params.limit));
  if (params?.offset !== undefined) qs.set('offset', String(params.offset));
  const query = qs.toString();
  return apiRequest<TutorHistoryResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/tutor/messages${query ? `?${query}` : ''}`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to AI Assistant API.',
      httpErrorPrefix: 'AI Assistant history fetch failed',
    }
  );
}

/**
 * Send a message to the student's AI Assistant (pre-delivery verified on backend).
 */
export async function sendTutorMessage(
  studentId: string,
  payload: TutorMessageRequestV1
): Promise<TutorMessageResponseV1> {
  return apiRequest<TutorMessageResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/tutor/messages`,
    {
      method: 'POST',
      body: payload,
      withCredentials: true,
      requiresAuth: true,
      requiresCsrf: true,
      networkErrorMessage: 'Failed to connect to AI Assistant API.',
      httpErrorPrefix: 'AI Assistant request failed',
    }
  );
}

/**
 * Clear persisted AI Assistant conversation history for a student.
 */
export async function clearTutorMessages(
  studentId: string
): Promise<{ student_id: string; deleted: number }> {
  return apiRequest<{ student_id: string; deleted: number }>(
    `/api/v1/students/${encodeURIComponent(studentId)}/tutor/messages`,
    {
      method: 'DELETE',
      withCredentials: true,
      requiresAuth: true,
      requiresCsrf: true,
      networkErrorMessage: 'Failed to connect to AI Assistant API.',
      httpErrorPrefix: 'Clear conversation failed',
    }
  );
}

/**
 * Fetch persistent, timezone-aware learning streak metrics for a student.
 */
export async function fetchStudentStreak(studentId: string): Promise<StudentStreakResponseV1> {
  const tzName =
    typeof Intl !== 'undefined' && Intl.DateTimeFormat
      ? Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
      : 'UTC';
  const offsetMinutes = -new Date().getTimezoneOffset();
  const params = new URLSearchParams({
    timezone: tzName,
    tz_offset_minutes: String(offsetMinutes),
  });
  return apiRequest<StudentStreakResponseV1>(
    `/api/v1/students/${encodeURIComponent(studentId)}/streak?${params.toString()}`,
    {
      method: 'GET',
      withCredentials: true,
      requiresAuth: true,
      networkErrorMessage: 'Failed to connect to Learning Streak API.',
      httpErrorPrefix: 'Learning streak fetch failed',
    }
  );
}

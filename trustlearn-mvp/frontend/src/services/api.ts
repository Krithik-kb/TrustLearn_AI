/**
 * Centralized API Integration Service for TrustLearn FastAPI backend.
 */

import type {
  HealthResponse,
  PersonalizationResponse,
  RankingRequest,
  RankingResponse,
  IntegrationResult,
  ContentTrustResult
} from '../types/api';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
    this.name = 'ApiError';
  }
}

/**
 * Checks system health and backend connectivity.
 */
export async function checkHealth(): Promise<HealthResponse> {
  try {
    const res = await fetch(`${API_BASE_URL}/health`);
    if (!res.ok) {
      throw new ApiError(`Health check failed with status ${res.status}`, res.status);
    }
    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Local AI Engine is offline or unreachable.', 0);
  }
}

/**
 * Executes multi-resource candidate ranking via POST /rank endpoint.
 */
export async function fetchRankings(request: RankingRequest): Promise<RankingResponse> {
  try {
    const res = await fetch(`${API_BASE_URL}/rank`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    });

    if (!res.ok) {
      const errorDetail = await res.json().catch(() => ({ detail: 'Unknown error' }));
      throw new ApiError(errorDetail.detail || `Ranking request failed (${res.status})`, res.status);
    }

    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Failed to connect to TrustLearn Ranking Engine.', 0);
  }
}

/**
 * Fetches PS-4 personalized recommendations for a student via GET /recommendations/{student_id}.
 */
export async function fetchPersonalization(studentId: string): Promise<PersonalizationResponse> {
  try {
    const res = await fetch(`${API_BASE_URL}/recommendations/${encodeURIComponent(studentId)}`);
    if (!res.ok) {
      const errorDetail = await res.json().catch(() => ({ detail: 'Unknown error' }));
      throw new ApiError(errorDetail.detail || `Personalization request failed (${res.status})`, res.status);
    }
    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Failed to connect to Personalization Engine.', 0);
  }
}

/**
 * Evaluates single candidate content across PS-4 and PS-2 via POST /integrate.
 */
export async function fetchIntegration(payload: {
  student_id: string;
  content_id: string;
  claims?: string[];
}): Promise<IntegrationResult> {
  try {
    const res = await fetch(`${API_BASE_URL}/integrate`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errorDetail = await res.json().catch(() => ({ detail: 'Unknown error' }));
      throw new ApiError(errorDetail.detail || `Integration request failed (${res.status})`, res.status);
    }

    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Failed to connect to Integration Layer.', 0);
  }
}

/**
 * Calculates TrustScore for content and claims via POST /trustscore.
 */
export async function fetchTrustScore(payload: {
  content_id?: string;
  claims?: string[];
  topic_id?: string;
}): Promise<ContentTrustResult> {
  try {
    const res = await fetch(`${API_BASE_URL}/trustscore`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errorDetail = await res.json().catch(() => ({ detail: 'Unknown error' }));
      throw new ApiError(errorDetail.detail || `TrustScore request failed (${res.status})`, res.status);
    }

    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Failed to connect to TrustScore Engine.', 0);
  }
}

/**
 * PS-4: Official GET /api/v1/students/{student_id}/mastery
 */
export async function fetchStudentMastery(studentId: string): Promise<import('../types/api').MasteryResponse> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/students/${encodeURIComponent(studentId)}/mastery`);
    if (!res.ok) {
      const errorDetail = await res.json().catch(() => ({ detail: 'Unknown error' }));
      throw new ApiError(errorDetail.detail || `Mastery fetch failed (${res.status})`, res.status);
    }
    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Failed to connect to Student Mastery Engine.', 0);
  }
}

/**
 * PS-2: Official POST /api/v1/verify
 */
export async function verifyClaimV1(payload: import('../types/api').VerifyRequestV1): Promise<import('../types/api').VerifyResponseV1> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/verify`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errorDetail = await res.json().catch(() => ({ detail: 'Unknown error' }));
      throw new ApiError(errorDetail.detail || `Verification request failed (${res.status})`, res.status);
    }

    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Failed to connect to PS-2 Verification Engine.', 0);
  }
}

/**
 * PS-4: Official POST /api/v1/recommend
 */
export async function fetchRecommendationsV1(
  studentId: string,
  topK: number = 5,
  currentTopic?: string
): Promise<import('../types/api').RecommendResponseV1> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/recommend`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        student_id: studentId,
        top_k: topK,
        context: currentTopic ? { current_topic: currentTopic } : undefined,
      }),
    });

    if (!res.ok) {
      const errorDetail = await res.json().catch(() => ({ detail: 'Unknown error' }));
      throw new ApiError(errorDetail.detail || `Recommendation request failed (${res.status})`, res.status);
    }

    return await res.json();
  } catch (err: unknown) {
    if (err instanceof ApiError) throw err;
    throw new ApiError('Failed to connect to Recommendation Engine.', 0);
  }
}

/**
 * Diagnostic ping to GET /api/v1/health or /health with latency measurement
 */
export async function pingBackendHealth(): Promise<{ status: string; latencyMs: number; service?: string; version?: string }> {
  const startTime = performance.now();
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/health`);
    const latencyMs = Math.round(performance.now() - startTime);
    if (!res.ok) {
      // Fallback to legacy /health
      const fallback = await fetch(`${API_BASE_URL}/health`);
      const fallbackLatency = Math.round(performance.now() - startTime);
      if (!fallback.ok) throw new ApiError(`Health check status ${fallback.status}`, fallback.status);
      const data = await fallback.json();
      return { status: data.status || 'online', latencyMs: fallbackLatency, version: data.version };
    }
    const data = await res.json();
    return { status: data.status || 'healthy', latencyMs, service: data.service, version: data.version };
  } catch {
    throw new ApiError('Backend unreachable', 0);
  }
}


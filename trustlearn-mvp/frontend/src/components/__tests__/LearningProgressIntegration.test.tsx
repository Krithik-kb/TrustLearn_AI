import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { App } from '../../App';
import { setAuthCsrfToken } from '../../services/api';
import type { EngagementEventItemV1, LearningProgressItemV1 } from '../../types/api';

describe('Learning Progress & Engagement Integration', () => {
  let progressStore: Record<string, LearningProgressItemV1[]>;
  let eventStore: Record<string, EngagementEventItemV1[]>;
  let failProgressOnce = false;
  let activeRole: 'student' | 'admin' = 'student';
  let nextEventId = 1;
  let nextProgressId = 1;

  beforeEach(() => {
    activeRole = 'student';
    setAuthCsrfToken(null);
    progressStore = {
      STU_001: [],
      STU_002: [
        {
          progress_id: 99,
          student_id: 'STU_002',
          content_id: 'CNT_001',
          content_title: 'Python Official Data Structures Guide',
          topic_id: 'TOPIC_001',
          topic_name: 'Arrays',
          status: 'in_progress',
          progress_percent: 50,
          time_spent_minutes: 10,
          last_accessed_at: '2026-12-08T10:00:00+00:00',
          updated_at: '2026-12-08T10:00:00+00:00',
          completed_at: null,
        },
      ],
    };
    eventStore = { STU_001: [], STU_002: [] };
    failProgressOnce = false;
    nextEventId = 1;
    nextProgressId = 1;

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = typeof input === 'string' ? input : input.toString();
        const method = (init?.method || 'GET').toUpperCase();

        if (url.endsWith('/api/v1/health')) {
          return new Response(
            JSON.stringify({ status: 'healthy', service: 'trustlearn-backend', version: '0.7.0' }),
            { status: 200 }
          );
        }

        if (url.endsWith('/api/v1/auth/me')) {
          if (activeRole === 'admin') {
            return new Response(
              JSON.stringify({
                user: {
                  user_id: 2,
                  username: 'admin01',
                  email: 'admin01@example.edu',
                  role: 'admin',
                  student_id: null,
                },
                csrf_token: 'csrf_admin_test',
                expires_at: '2026-12-09T00:00:00+00:00',
              }),
              { status: 200 }
            );
          }
          return new Response(
            JSON.stringify({
              user: {
                user_id: 1,
                username: 'stu001',
                email: 'stu001@example.edu',
                role: 'student',
                student_id: 'STU_001',
              },
              csrf_token: 'csrf_stu001_test',
              expires_at: '2026-12-09T00:00:00+00:00',
            }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/students?') || url.endsWith('/api/v1/students')) {
          return new Response(
            JSON.stringify({
              total: 2,
              limit: 50,
              offset: 0,
              students: [
                {
                  student_id: 'STU_001',
                  name: 'Aarav Sharma',
                  course: 'Computer Science',
                  semester: 1,
                  overall_score: 64,
                  learning_preference: 'visual',
                  time_available_minutes: 45,
                  programming_experience: 'beginner',
                  synthetic: true,
                },
                {
                  student_id: 'STU_002',
                  name: 'Ananya Verma',
                  course: 'Information Technology',
                  semester: 2,
                  overall_score: 78,
                  learning_preference: 'textual',
                  time_available_minutes: 60,
                  programming_experience: 'intermediate',
                  synthetic: true,
                },
              ],
            }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/content')) {
          return new Response(
            JSON.stringify({
              total: 1,
              limit: 50,
              offset: 0,
              items: [
                {
                  content_id: 'CNT_001',
                  title: 'Python Official Data Structures Guide',
                  topic_id: 'TOPIC_001',
                  topic_name: 'Arrays',
                  subject: 'Data Structures',
                  content_type: 'article',
                  difficulty: 'beginner',
                  estimated_minutes: 20,
                  description: 'Official Python documentation explaining lists and arrays.',
                  learning_objective: 'Understand array indexing and list operations.',
                  source_type: 'official_docs',
                  source_name: 'Python Software Foundation',
                  source_url: 'https://docs.python.org/3/tutorial/datastructures.html',
                  synthetic: false,
                },
              ],
            }),
            { status: 200 }
          );
        }

        const masteryMatch = url.match(/\/api\/v1\/students\/([^/]+)\/mastery/);
        if (masteryMatch) {
          const sid = decodeURIComponent(masteryMatch[1]);
          return new Response(
            JSON.stringify({
              student_id: sid,
              student_name: sid === 'STU_002' ? 'Ananya Verma' : 'Aarav Sharma',
              programming_experience: 'beginner',
              learning_preference: 'visual',
              primary_weaknesses: ['TOPIC_002'],
              developing_topics: [],
              mastered_topics: ['TOPIC_001'],
              topic_mastery: [
                {
                  topic_id: 'TOPIC_001',
                  topic_name: 'Arrays',
                  assessment_score: 85,
                  mastery_level: 'mastery',
                  questions_attempted: 10,
                  questions_correct: 8,
                },
              ],
            }),
            { status: 200 }
          );
        }

        if (url.endsWith('/rank') && method === 'POST') {
          const body = JSON.parse(String(init?.body || '{}'));
          return new Response(
            JSON.stringify({
              student_id: body.student_id,
              total_candidates_evaluated: 1,
              ranking_policy_summary: 'Safety-first ranking active',
              ranked_resources: [
                {
                  rank: 1,
                  content_id: 'CNT_001',
                  title: 'Python Official Data Structures Guide',
                  topic_id: 'TOPIC_001',
                  topic_name: 'Arrays',
                  content_type: 'article',
                  personalization_score: 0.9,
                  trust_score: 95,
                  integration_status: 'READY',
                  ranking_score: 0.92,
                  safety_penalty_applied: 0,
                  ranking_reason: 'Matches weak topic',
                  integration_detail: {
                    student_id: body.student_id,
                    content_id: 'CNT_001',
                    title: 'Python Official Data Structures Guide',
                    topic_id: 'TOPIC_001',
                    topic_name: 'Arrays',
                    personalization: {
                      score: 0.9,
                      factors: {
                        topic_relevance: 0.9,
                        difficulty_fit: 0.9,
                        prerequisite_relevance: 0.9,
                        time_fit: 0.9,
                        preference_match: 0.9,
                      },
                      explanation: 'Strong match',
                    },
                    trust: {
                      score: 95,
                      status: 'HIGH_TRUST',
                      evidence_coverage: 1,
                      claims_evaluated: 1,
                      claim_results: [],
                      explanation: 'Verified',
                    },
                    integration: {
                      status: 'READY',
                      decision_basis: 'High trust',
                      explanation: 'Safe',
                    },
                  },
                },
              ],
            }),
            { status: 200 }
          );
        }

        const progressUpsertMatch = url.match(/\/api\/v1\/students\/([^/]+)\/progress\/([^/?]+)/);
        if (progressUpsertMatch && (method === 'PUT' || method === 'PATCH')) {
          const sid = decodeURIComponent(progressUpsertMatch[1]);
          const cid = decodeURIComponent(progressUpsertMatch[2]);
          const body = JSON.parse(String(init?.body || '{}'));
          const list = progressStore[sid] || [];
          const existingIdx = list.findIndex((p) => p.content_id === cid);
          const nowIso = '2026-12-08T12:00:00+00:00';
          const prev = existingIdx >= 0 ? list[existingIdx] : null;
          const nextStatus = body.status ?? prev?.status ?? 'not_started';
          const nextPercent = body.progress_percent ?? prev?.progress_percent ?? 0;
          const item: LearningProgressItemV1 = {
            progress_id: prev?.progress_id ?? nextProgressId++,
            student_id: sid,
            content_id: cid,
            content_title: 'Python Official Data Structures Guide',
            topic_id: 'TOPIC_001',
            topic_name: 'Arrays',
            status: nextStatus,
            progress_percent: nextPercent,
            time_spent_minutes: body.time_spent_minutes ?? prev?.time_spent_minutes ?? 0,
            last_accessed_at: nowIso,
            updated_at: nowIso,
            completed_at: nextStatus === 'completed' ? nowIso : null,
          };
          if (existingIdx >= 0) {
            list[existingIdx] = item;
          } else {
            list.push(item);
          }
          progressStore[sid] = list;
          return new Response(JSON.stringify(item), { status: 200 });
        }

        const progressGetMatch = url.match(/\/api\/v1\/students\/([^/]+)\/progress/);
        if (progressGetMatch && method === 'GET') {
          if (failProgressOnce) {
            failProgressOnce = false;
            return new Response(JSON.stringify({ detail: 'Database temporarily unavailable' }), {
              status: 500,
            });
          }
          const sid = decodeURIComponent(progressGetMatch[1]);
          const items = progressStore[sid] || [];
          return new Response(
            JSON.stringify({ student_id: sid, total: items.length, limit: 100, offset: 0, items }),
            { status: 200 }
          );
        }

        const eventsMatch = url.match(/\/api\/v1\/students\/([^/]+)\/engagement-events/);
        if (eventsMatch && method === 'POST') {
          const sid = decodeURIComponent(eventsMatch[1]);
          const body = JSON.parse(String(init?.body || '{}'));
          const ev: EngagementEventItemV1 = {
            event_id: nextEventId++,
            student_id: sid,
            content_id: body.content_id || null,
            topic_id: body.content_id ? 'TOPIC_001' : null,
            event_type: body.event_type,
            duration_seconds: body.duration_seconds ?? 0,
            metadata: body.metadata || {},
            created_at: '2026-12-08T12:00:00+00:00',
          };
          eventStore[sid] = [ev, ...(eventStore[sid] || [])];
          return new Response(JSON.stringify(ev), { status: 201 });
        }

        if (eventsMatch && method === 'GET') {
          const sid = decodeURIComponent(eventsMatch[1]);
          const events = eventStore[sid] || [];
          return new Response(
            JSON.stringify({ student_id: sid, total: events.length, limit: 10, offset: 0, events }),
            { status: 200 }
          );
        }

        if (url.includes('/assessments')) {
          return new Response(
            JSON.stringify({ student_id: 'STU_001', total: 0, limit: 20, offset: 0, assessments: [] }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/topics/')) {
          return new Response(
            JSON.stringify({ topic_id: 'TOPIC_001', topic_name: 'Arrays', total: 0, questions: [] }),
            { status: 200 }
          );
        }

        return new Response(JSON.stringify({ detail: `Unhandled mock URL: ${url}` }), { status: 404 });
      })
    );
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it('persists lesson start, progress update, completion, and retains state across remount/refresh', async () => {
    const { unmount } = render(<App />);

    // Empty activity state initially instead of hardcoded fake activity
    await waitFor(() => {
      expect(screen.getByText('No recorded activity yet for this student.')).toBeInTheDocument();
    });

    // Navigate to My Learning
    fireEvent.click(screen.getAllByRole('button', { name: /My Learning/i })[0]);

    await waitFor(() => {
      expect(screen.getByText('Python Official Data Structures Guide')).toBeInTheDocument();
    }, { timeout: 5000 });
    expect(screen.getByText(/not started • 0%/i)).toBeInTheDocument();

    // Start lesson -> PUT in_progress + POST content_started
    fireEvent.click(screen.getByRole('button', { name: 'Start Lesson' }));
    await waitFor(() => {
      expect(screen.getByText(/in progress • 10%/i)).toBeInTheDocument();
    });

    // Update progress (+25%) -> PATCH 35%
    fireEvent.click(screen.getByRole('button', { name: '+25% Progress' }));
    await waitFor(() => {
      expect(screen.getByText(/in progress • 35%/i)).toBeInTheDocument();
    });

    // Simulate page refresh by unmounting and remounting App
    unmount();
    render(<App />);
    const learningButtonsAfterRemount = await screen.findAllByRole('button', { name: /My Learning/i });
    fireEvent.click(learningButtonsAfterRemount[0]);

    await waitFor(() => {
      expect(screen.getByText(/in progress • 35%/i)).toBeInTheDocument();
    });

    // Complete lesson -> PUT completed 100% + POST content_completed
    fireEvent.click(screen.getByRole('button', { name: 'Complete Lesson' }));
    await waitFor(() => {
      expect(screen.getByText(/completed • 100%/i)).toBeInTheDocument();
    });

    expect(eventStore.STU_001.some((e) => e.event_type === 'content_started')).toBe(true);
    expect(eventStore.STU_001.some((e) => e.event_type === 'content_completed')).toBe(true);
  });

  it('records recommendation clicks and uses inspected student ID consistently for admin', async () => {
    activeRole = 'admin';
    render(<App />);

    // Admin starts on Student Directory; inspect Ananya Verma (STU_002)
    await waitFor(() => {
      expect(screen.getByText('Ananya Verma')).toBeInTheDocument();
    });
    const inspectBtns = screen.getAllByRole('button', { name: 'Inspect' });
    fireEvent.click(inspectBtns[1]);

    await waitFor(() => {
      expect(screen.getByText(/Welcome back, Ananya Verma!/i)).toBeInTheDocument();
    });

    // Open Learning Path (Recommendations) and click Start Learning
    fireEvent.click(screen.getByRole('button', { name: 'Learning Path' }));
    const startBtn = await screen.findByRole('button', { name: 'Start Learning' });
    fireEvent.click(startBtn);

    await waitFor(() => {
      expect(eventStore.STU_002.some((e) => e.event_type === 'recommendation_clicked')).toBe(true);
      expect(eventStore.STU_002.some((e) => e.event_type === 'content_started')).toBe(true);
    });
  });

  it('displays error and retry state when learning progress API fails', async () => {
    failProgressOnce = true;
    render(<App />);

    const learningButtonsOnError = await screen.findAllByRole('button', { name: /My Learning/i });
    fireEvent.click(learningButtonsOnError[0]);

    await waitFor(() => {
      expect(screen.getByText('Unable to Load Learning Progress')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));

    await waitFor(() => {
      expect(screen.getByText('Python Official Data Structures Guide')).toBeInTheDocument();
    });
  });
});

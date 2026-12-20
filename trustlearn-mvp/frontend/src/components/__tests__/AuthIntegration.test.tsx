import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { App } from '../../App';
import { setAuthCsrfToken } from '../../services/api';

describe('Frontend Authentication & RBAC Integration', () => {
  let activeRole: 'none' | 'student' | 'admin' = 'none';
  let capturedRequests: Array<{ url: string; method: string; headers: Headers; credentials?: RequestCredentials }> = [];
  let force401OnProgress = false;

  beforeEach(() => {
    activeRole = 'none';
    capturedRequests = [];
    force401OnProgress = false;
    setAuthCsrfToken(null);

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = typeof input === 'string' ? input : input.toString();
        const method = (init?.method || 'GET').toUpperCase();
        const headers = new Headers(init?.headers);
        capturedRequests.push({ url, method, headers, credentials: init?.credentials });

        if (url.endsWith('/api/v1/health')) {
          return new Response(
            JSON.stringify({ status: 'healthy', service: 'trustlearn-backend', version: '0.7.0' }),
            { status: 200 }
          );
        }

        if (url.endsWith('/api/v1/auth/login') && method === 'POST') {
          const body = JSON.parse(String(init?.body || '{}'));
          if (body.username === 'stu001' && body.password === 'StudentPass#001') {
            activeRole = 'student';
            return new Response(
              JSON.stringify({
                user: {
                  user_id: 1,
                  username: 'stu001',
                  email: 'stu001@example.edu',
                  role: 'student',
                  student_id: 'STU_001',
                },
                csrf_token: 'csrf_student_token',
                expires_at: '2026-12-09T00:00:00+00:00',
              }),
              { status: 200 }
            );
          }
          if (body.username === 'admin01' && body.password === 'AdminPass#99') {
            activeRole = 'admin';
            return new Response(
              JSON.stringify({
                user: {
                  user_id: 2,
                  username: 'admin01',
                  email: 'admin01@example.edu',
                  role: 'admin',
                  student_id: null,
                },
                csrf_token: 'csrf_admin_token',
                expires_at: '2026-12-09T00:00:00+00:00',
              }),
              { status: 200 }
            );
          }
          return new Response(JSON.stringify({ detail: 'Invalid username or password.' }), {
            status: 401,
          });
        }

        if (url.endsWith('/api/v1/auth/me') && method === 'GET') {
          if (activeRole === 'none') {
            return new Response(JSON.stringify({ detail: 'Authentication required.' }), {
              status: 401,
            });
          }
          if (activeRole === 'student') {
            return new Response(
              JSON.stringify({
                user: {
                  user_id: 1,
                  username: 'stu001',
                  email: 'stu001@example.edu',
                  role: 'student',
                  student_id: 'STU_001',
                },
                csrf_token: 'csrf_student_token',
                expires_at: '2026-12-09T00:00:00+00:00',
              }),
              { status: 200 }
            );
          }
          return new Response(
            JSON.stringify({
              user: {
                user_id: 2,
                username: 'admin01',
                email: 'admin01@example.edu',
                role: 'admin',
                student_id: null,
              },
              csrf_token: 'csrf_admin_token',
              expires_at: '2026-12-09T00:00:00+00:00',
            }),
            { status: 200 }
          );
        }

        if (url.endsWith('/api/v1/auth/logout') && method === 'POST') {
          activeRole = 'none';
          return new Response(
            JSON.stringify({ status: 'logged_out', message: 'Session terminated successfully.' }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/students?') || url.endsWith('/api/v1/students')) {
          if (activeRole !== 'admin') {
            return new Response(JSON.stringify({ detail: 'Administrator privileges required.' }), {
              status: 403,
            });
          }
          return new Response(
            JSON.stringify({
              total: 1,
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
                  title: 'Python Lists & Arrays',
                  topic_id: 'TOPIC_001',
                  topic_name: 'Arrays',
                  subject: 'Data Structures',
                  content_type: 'article',
                  difficulty: 'beginner',
                  estimated_minutes: 20,
                  description: 'Lists and arrays',
                  learning_objective: 'Understand arrays',
                  source_type: 'official_docs',
                  source_name: 'PSF',
                  source_url: 'https://docs.python.org',
                  synthetic: false,
                },
              ],
            }),
            { status: 200 }
          );
        }

        if (url.includes('/mastery')) {
          return new Response(
            JSON.stringify({
              student_id: 'STU_001',
              student_name: 'Aarav Sharma',
              programming_experience: 'beginner',
              learning_preference: 'visual',
              primary_weaknesses: ['TOPIC_002'],
              developing_topics: [],
              mastered_topics: ['TOPIC_001'],
              topic_mastery: [],
            }),
            { status: 200 }
          );
        }

        if (url.includes('/progress/CNT_001') && (method === 'PUT' || method === 'PATCH')) {
          return new Response(
            JSON.stringify({
              progress_id: 1,
              student_id: 'STU_001',
              content_id: 'CNT_001',
              content_title: 'Python Lists & Arrays',
              topic_id: 'TOPIC_001',
              topic_name: 'Arrays',
              status: 'in_progress',
              progress_percent: 10,
              time_spent_minutes: 0,
              updated_at: '2026-12-08T12:00:00+00:00',
            }),
            { status: 200 }
          );
        }

        if (url.includes('/progress')) {
          if (force401OnProgress) {
            return new Response(JSON.stringify({ detail: 'Invalid, expired, or revoked session.' }), {
              status: 401,
            });
          }
          return new Response(
            JSON.stringify({ student_id: 'STU_001', total: 0, limit: 100, offset: 0, items: [] }),
            { status: 200 }
          );
        }

        if (url.includes('/engagement-events')) {
          if (method === 'POST') {
            return new Response(
              JSON.stringify({
                event_id: 1,
                student_id: 'STU_001',
                content_id: 'CNT_001',
                topic_id: 'TOPIC_001',
                event_type: 'content_started',
                duration_seconds: 0,
                metadata: {},
                created_at: '2026-12-08T12:00:00+00:00',
              }),
              { status: 201 }
            );
          }
          return new Response(
            JSON.stringify({ student_id: 'STU_001', total: 0, limit: 10, offset: 0, events: [] }),
            { status: 200 }
          );
        }

        if (url.endsWith('/rank')) {
          return new Response(
            JSON.stringify({
              student_id: 'STU_001',
              total_candidates_evaluated: 0,
              ranking_policy_summary: 'Active',
              ranked_resources: [],
            }),
            { status: 200 }
          );
        }

        return new Response(JSON.stringify({ detail: 'Not found' }), { status: 404 });
      })
    );
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it('blocks protected views while unauthenticated and handles invalid then valid student login with CSRF & isolation', async () => {
    render(<App />);

    // Unauthenticated -> renders LoginView, never protected tabs
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Sign In' })).toBeInTheDocument();
    });
    expect(screen.queryByText('Welcome back')).not.toBeInTheDocument();

    // Invalid login shows backend error
    fireEvent.change(screen.getByLabelText('Username or Email'), { target: { value: 'stu001' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'wrong' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Invalid username or password.');
    });

    // Login request did NOT attach CSRF token, and used credentials: 'include'
    const loginCall = capturedRequests.find((r) => r.url.endsWith('/api/v1/auth/login'));
    expect(loginCall?.credentials).toBe('include');
    expect(loginCall?.headers.get('X-CSRF-Token')).toBeNull();

    // Valid student login
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'StudentPass#001' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }));

    await waitFor(() => {
      expect(screen.getByText('Welcome back, Aarav Sharma!')).toBeInTheDocument();
    });

    // Student identity isolation: no student switcher dropdown, no Student Directory link, no /api/v1/students call
    expect(screen.queryByTitle('Select active student context')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Student Directory' })).not.toBeInTheDocument();
    expect(capturedRequests.some((r) => r.url.endsWith('/api/v1/students'))).toBe(false);

    // Mutating request attaches X-CSRF-Token
    fireEvent.click(screen.getByRole('button', { name: 'My Learning' }));
    const startBtn = await screen.findByRole('button', { name: 'Start Lesson' });
    fireEvent.click(startBtn);

    await waitFor(() => {
      const putCall = capturedRequests.find(
        (r) => r.method === 'PUT' && r.url.includes('/progress/CNT_001')
      );
      expect(putCall).toBeDefined();
      expect(putCall?.credentials).toBe('include');
      expect(putCall?.headers.get('X-CSRF-Token')).toBe('csrf_student_token');
    });

    // Logout sends CSRF token and returns to LoginView
    fireEvent.click(screen.getByRole('button', { name: 'Sign Out' }));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Sign In' })).toBeInTheDocument();
    });
    const logoutCall = capturedRequests.find((r) => r.url.endsWith('/api/v1/auth/logout'));
    expect(logoutCall?.headers.get('X-CSRF-Token')).toBe('csrf_student_token');
  });

  it('restores active admin session and handles admin directory without treating admin as a student', async () => {
    activeRole = 'admin';
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Student Directory (Admin)')).toBeInTheDocument();
    });
    expect(screen.getByText('Aarav Sharma')).toBeInTheDocument();

    // Inspecting a student navigates to their Performance view
    fireEvent.click(screen.getByRole('button', { name: 'Inspect' }));
    await waitFor(() => {
      expect(screen.getByText('Welcome back, Aarav Sharma!')).toBeInTheDocument();
    });
  });

  it('clears auth state and returns to login when a protected endpoint returns 401 (expired session)', async () => {
    activeRole = 'student';
    force401OnProgress = true;
    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Sign In' })).toBeInTheDocument();
      expect(
        screen.getByText('Your session has expired or is invalid. Please sign in again.')
      ).toBeInTheDocument();
    });
  });
});

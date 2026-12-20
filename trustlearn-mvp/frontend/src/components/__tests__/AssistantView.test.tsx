import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { App } from '../../App';
import { setAuthCsrfToken } from '../../services/api';

describe('TrustLearn AI Assistant Integration', () => {
  let messagesStore: Array<Record<string, unknown>> = [];
  let nextMsgId = 1;
  let forceSendError = false;

  beforeEach(() => {
    messagesStore = [];
    nextMsgId = 1;
    forceSendError = false;
    setAuthCsrfToken(null);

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
          return new Response(
            JSON.stringify({
              user: {
                user_id: 1,
                username: 'stu001',
                email: 'stu001@example.edu',
                role: 'student',
                student_id: 'STU_001',
              },
              csrf_token: 'csrf_assistant_test',
              expires_at: '2026-12-18T00:00:00+00:00',
            }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/content')) {
          return new Response(
            JSON.stringify({ total: 0, limit: 50, offset: 0, items: [] }),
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
              primary_weaknesses: ['TOPIC_007'],
              developing_topics: [],
              mastered_topics: [],
              topic_mastery: [
                {
                  topic_id: 'TOPIC_007',
                  topic_name: 'Stacks',
                  assessment_score: 48,
                  mastery_level: 'weakness',
                  questions_attempted: 5,
                  questions_correct: 2,
                },
              ],
            }),
            { status: 200 }
          );
        }

        if (url.includes('/assessments')) {
          return new Response(
            JSON.stringify({ student_id: 'STU_001', total: 0, limit: 20, offset: 0, assessments: [] }),
            { status: 200 }
          );
        }

        if (url.includes('/progress')) {
          return new Response(
            JSON.stringify({ student_id: 'STU_001', total: 0, limit: 100, offset: 0, items: [] }),
            { status: 200 }
          );
        }

        if (url.includes('/engagement-events')) {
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

        if (url.includes('/tutor/messages') && method === 'GET') {
          return new Response(
            JSON.stringify({
              student_id: 'STU_001',
              total: messagesStore.length,
              limit: 50,
              offset: 0,
              messages: messagesStore,
            }),
            { status: 200 }
          );
        }

        if (url.includes('/tutor/messages') && method === 'DELETE') {
          messagesStore = [];
          return new Response(JSON.stringify({ student_id: 'STU_001', deleted: 2 }), {
            status: 200,
          });
        }

        if (url.includes('/tutor/messages') && method === 'POST') {
          if (forceSendError) {
            return new Response(JSON.stringify({ detail: 'Tutor service unavailable' }), {
              status: 503,
            });
          }
          const body = JSON.parse(String(init?.body || '{}'));
          const text: string = body.message || '';
          const studentMsg = {
            message_id: nextMsgId++,
            student_id: 'STU_001',
            role: 'student',
            message_text: text,
            topic_id: body.topic_id || null,
            intent: body.intent || 'explanation',
            released: true,
            sources: [],
            created_at: '2026-12-17T00:00:00+00:00',
          };

          const isBlocked = text.toLowerCase().includes('blocked');
          const tutorMsg = {
            message_id: nextMsgId++,
            student_id: 'STU_001',
            role: 'tutor',
            message_text: isBlocked
              ? 'Response withheld by TrustLearn Pre-Delivery Verification (BLOCK).'
              : text.toLowerCase().includes('pdf')
                ? 'Open Verify Content from the left sidebar and select Document (PDF/DOCX/TXT).'
                : 'Verified Explanation: A stack operates on Last-In-First-Out (LIFO) ordering.',
            topic_id: body.topic_id || 'TOPIC_007',
            intent: body.intent || 'explanation',
            verification_request_id: 'pdv_test_1',
            release_decision: isBlocked ? 'BLOCK' : 'RELEASE',
            released: !isBlocked,
            verification_report: {
              reliability_score: isBlocked ? 15.0 : 95.0,
              hallucination_probability: isBlocked ? 0.85 : 0.03,
              confidence: 0.9,
              factual_consistency: isBlocked ? 0.0 : 1.0,
              source_credibility: 0.9,
              verdict: isBlocked ? 'fabricated' : 'trustworthy',
              flagged_spans: [],
              claim_details: [
                {
                  text: 'A stack operates on LIFO order.',
                  start: 0,
                  end: 31,
                  label: isBlocked ? 'CONTRADICTED' : 'SUPPORTED',
                  explanation: 'Checked against NIST DADS.',
                  evidence: [],
                },
              ],
              claims_evaluated: 1,
              issues: [],
              correction_recommendations: [],
              explanation: 'Pre-delivery verification complete.',
              request_id: 'pdv_test_1',
              source_system: 'trustlearn_ai_tutor',
              content_key: 'tutor_STU_001',
              version: 1,
              release_decision: isBlocked ? 'BLOCK' : 'RELEASE',
              released: !isBlocked,
              regeneration_requested: isBlocked,
              created_at: '2026-12-17T00:00:00+00:00',
            },
            sources: [
              {
                kind: 'evidence',
                id: 'EVD_001',
                title: 'Stack LIFO definition',
                source_name: 'NIST DADS',
                source_url: 'https://xlinux.nist.gov/dads/HTML/stack.html',
              },
            ],
            created_at: '2026-12-17T00:00:01+00:00',
          };

          messagesStore = [...messagesStore, studentMsg, tutorMsg];
          return new Response(
            JSON.stringify({
              student_message: studentMsg,
              tutor_message: tutorMsg,
              personalization_summary: {
                student_id: 'STU_001',
                student_name: 'Aarav Sharma',
                query_category: text.toLowerCase().includes('pdf')
                  ? 'navigation_help'
                  : 'learning_content',
                resolved_topic_id: 'TOPIC_007',
                resolved_topic_name: 'Stacks',
                weak_topics: ['TOPIC_007'],
                mode: 'retrieval_grounded_offline',
              },
            }),
            { status: 201 }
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

  it('supports sending messages, inspecting verification report, BLOCK withholding, error handling, and clearing history', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Welcome back, Aarav Sharma!')).toBeInTheDocument();
    });

    // Navigate to AI Assistant
    fireEvent.click(screen.getByRole('button', { name: /AI Assistant/i }));
    expect(
      await screen.findByText('AI Learning & Navigation Assistant')
    ).toBeInTheDocument();

    // 1. Send navigation quick prompt
    fireEvent.click(screen.getByRole('button', { name: /How do I verify a PDF\?/i }));
    expect(
      await screen.findByText(/Open Verify Content from the left sidebar/i)
    ).toBeInTheDocument();

    // 2. Inspect Verification Report
    fireEvent.click(screen.getByRole('button', { name: /Inspect Verification Report/i }));
    expect(await screen.findByText(/TrustScore: 95\.0 \/ 100/i)).toBeInTheDocument();

    // 3. Send a message that triggers BLOCK decision -> withheld banner shown
    const input = screen.getByLabelText(/Ask TrustLearn AI Assistant/i);
    fireEvent.change(input, { target: { value: 'blocked claim test' } });
    fireEvent.click(screen.getByRole('button', { name: /Send/i }));

    expect(
      await screen.findByText(/Response withheld by TrustLearn Pre-Delivery Verification \(BLOCK\)/i)
    ).toBeInTheDocument();
    expect(screen.getByText('BLOCKED (WITHHELD)')).toBeInTheDocument();

    // 4. Error handling on backend failure
    forceSendError = true;
    fireEvent.change(input, { target: { value: 'Another question' } });
    fireEvent.click(screen.getByRole('button', { name: /Send/i }));
    expect(await screen.findByText('Tutor service unavailable')).toBeInTheDocument();

    // 5. Clear conversation
    fireEvent.click(screen.getByRole('button', { name: /Clear Conversation/i }));
    await waitFor(() => {
      expect(
        screen.getByText('Start a conversation with TrustLearn Assistant')
      ).toBeInTheDocument();
    });
  });
});

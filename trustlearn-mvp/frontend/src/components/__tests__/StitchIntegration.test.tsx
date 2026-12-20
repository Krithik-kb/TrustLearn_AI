import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { App } from '../../App';
import { setAuthCsrfToken } from '../../services/api';
import { PerformanceDashboard } from '../PerformanceDashboard';
import { HomeView } from '../HomeView';

describe('Stitch Dashboard Integration & Adaptive Assessment Flow', () => {
  let topicScore = 45;
  let assessmentsList: Array<Record<string, unknown>> = [];
  let rankCallCount = 0;
  let progressCallCount = 0;

  beforeEach(() => {
    topicScore = 45;
    assessmentsList = [];
    rankCallCount = 0;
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
              csrf_token: 'csrf_stitch_test',
              expires_at: '2026-12-09T00:00:00+00:00',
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
                  title: 'Arrays & Indexing Fundamentals',
                  topic_id: 'TOPIC_001',
                  topic_name: 'Arrays',
                  subject: 'Data Structures',
                  content_type: 'article',
                  difficulty: 'beginner',
                  estimated_minutes: 15,
                  description: 'O(1) indexing in contiguous arrays.',
                  learning_objective: 'Master array indexing.',
                  source_type: 'official_docs',
                  source_name: 'NIST DADS',
                  source_url: 'https://xlinux.nist.gov/dads/HTML/array.html',
                  synthetic: false,
                },
              ],
            }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/students/STU_001/mastery')) {
          return new Response(
            JSON.stringify({
              student_id: 'STU_001',
              student_name: 'Aarav Sharma',
              programming_experience: 'beginner',
              learning_preference: 'visual',
              primary_weaknesses: topicScore < 60 ? ['TOPIC_001'] : [],
              developing_topics: topicScore >= 60 && topicScore < 80 ? ['TOPIC_001'] : [],
              mastered_topics: topicScore >= 80 ? ['TOPIC_001'] : [],
              topic_mastery: [
                {
                  topic_id: 'TOPIC_001',
                  topic_name: 'Arrays',
                  assessment_score: topicScore,
                  mastery_level:
                    topicScore >= 80 ? 'mastery' : topicScore >= 60 ? 'developing' : 'weakness',
                  questions_attempted: 10,
                  questions_correct: Math.round(topicScore / 10),
                },
              ],
            }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/topics/TOPIC_001/questions')) {
          return new Response(
            JSON.stringify({
              topic_id: 'TOPIC_001',
              topic_name: 'Arrays',
              total: 2,
              questions: [
                {
                  question_id: 'Q_001',
                  topic_id: 'TOPIC_001',
                  question_text: 'What is the time complexity of array index access?',
                  options: { A: 'O(1)', B: 'O(log n)', C: 'O(n)', D: 'O(n^2)' },
                  difficulty: 'easy',
                  synthetic: false,
                  source_note: 'TrustLearn Curated CS Question Bank (v1)',
                },
                {
                  question_id: 'Q_002',
                  topic_id: 'TOPIC_001',
                  question_text: 'What is the worst-case complexity of inserting at index 0 of an array?',
                  options: { A: 'O(1)', B: 'O(log n)', C: 'O(n)', D: 'O(n^2)' },
                  difficulty: 'easy',
                  synthetic: false,
                  source_note: 'TrustLearn Curated CS Question Bank (v1)',
                },
              ],
            }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/students/STU_001/assessments') && method === 'POST') {
          const body = JSON.parse(String(init?.body || '{}'));
          expect(Array.isArray(body.answers)).toBe(true);
          expect(body.questions_correct).toBeUndefined();
          expect(body.questions_attempted).toBeUndefined();
          const prev = topicScore;
          topicScore = 82;
          const record = {
            assessment_id: 1,
            student_id: 'STU_001',
            topic_id: body.topic_id,
            topic_name: 'Arrays',
            content_id: body.content_id || null,
            questions_attempted: 2,
            questions_correct: 2,
            assessment_score: 100,
            previous_mastery_score: prev,
            updated_mastery_score: topicScore,
            previous_mastery_level: prev >= 80 ? 'mastery' : prev >= 60 ? 'developing' : 'weakness',
            updated_mastery_level: 'mastery',
            idempotency_key: body.idempotency_key || null,
            submitted_at: '2026-12-16T12:00:00+00:00',
            duplicate: false,
            question_results: [
              {
                question_id: 'Q_001',
                question_text: 'What is the time complexity of array index access?',
                selected_option: 'A',
                correct_option: 'A',
                is_correct: true,
                explanation: 'Contiguous arrays support O(1) direct indexing.',
              },
              {
                question_id: 'Q_002',
                question_text: 'What is the worst-case complexity of inserting at index 0 of an array?',
                selected_option: 'C',
                correct_option: 'C',
                is_correct: true,
                explanation: 'Inserting at index 0 shifts n elements in O(n) time.',
              },
            ],
          };
          assessmentsList = [record, ...assessmentsList];
          return new Response(JSON.stringify(record), { status: 201 });
        }

        if (url.includes('/api/v1/students/STU_001/assessments') && method === 'GET') {
          return new Response(
            JSON.stringify({
              student_id: 'STU_001',
              total: assessmentsList.length,
              limit: 20,
              offset: 0,
              assessments: assessmentsList,
            }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/students/STU_001/progress')) {
          progressCallCount += 1;
          return new Response(
            JSON.stringify({ student_id: 'STU_001', total: 0, limit: 100, offset: 0, items: [] }),
            { status: 200 }
          );
        }

        if (url.includes('/api/v1/students/STU_001/engagement-events')) {
          return new Response(
            JSON.stringify({ student_id: 'STU_001', total: 0, limit: 10, offset: 0, events: [] }),
            { status: 200 }
          );
        }

        if (url.endsWith('/rank') && method === 'POST') {
          rankCallCount += 1;
          return new Response(
            JSON.stringify({
              student_id: 'STU_001',
              total_candidates_evaluated: 1,
              ranking_policy_summary: 'Safety-first ranking active',
              ranked_resources: [
                {
                  rank: 1,
                  content_id: 'CNT_001',
                  title:
                    topicScore >= 80
                      ? 'Advanced Graph Traversal Practice'
                      : 'Arrays & Indexing Fundamentals',
                  topic_id: 'TOPIC_001',
                  topic_name: 'Arrays',
                  content_type: 'article',
                  personalization_score: 0.9,
                  trust_score: 95,
                  integration_status: 'READY',
                  ranking_score: 0.92,
                  safety_penalty_applied: 0,
                  ranking_reason:
                    topicScore >= 80
                      ? 'Mastery reached; advancing to next topic'
                      : 'Addresses weak Arrays topic',
                  integration_detail: {
                    student_id: 'STU_001',
                    content_id: 'CNT_001',
                    title: 'Arrays & Indexing Fundamentals',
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

        return new Response(JSON.stringify({ detail: `Unhandled mock URL: ${url}` }), { status: 404 });
      })
    );
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it('submits an assessment, updates mastery, refreshes recommendations, and navigates all 6 Stitch routes', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Welcome back, Aarav Sharma!')).toBeInTheDocument();
    });

    // 1. Navigate to Dashboard (Home) route and verify student-friendly top bar
    expect(screen.queryByText(/TrustEngine API v1: Online/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Live SQLite Mastery Sync/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Dashboard/i }));
    expect(await screen.findByText(/Welcome back, Aarav/i)).toBeInTheDocument();

    // 2. Navigate to Practice & Assessments and complete the server-graded quiz
    fireEvent.click(screen.getByRole('button', { name: /Practice & Assessments/i }));

    expect(await screen.findByText('Topic Mastery Assessment')).toBeInTheDocument();
    expect(await screen.findByText(/What is the time complexity of array index access\?/i)).toBeInTheDocument();

    // Validation: submitting before answering all questions fails cleanly
    fireEvent.click(screen.getByRole('button', { name: /Submit Answers/i }));
    expect(
      await screen.findByText(/Please answer all 2 questions before submitting \(2 remaining\)\./i)
    ).toBeInTheDocument();

    // Select answers for Q1 and Q2 and submit -> updates mastery 45% -> 82% and refreshes recommendations & progress
    const radios = screen.getAllByRole('radio');
    fireEvent.click(radios[0]); // Q1 -> A
    fireEvent.click(radios[6]); // Q2 -> C
    fireEvent.click(screen.getByRole('button', { name: /Submit Answers/i }));

    const confirmation = await screen.findByTestId('assessment-confirmation');
    expect(confirmation).toHaveTextContent('45%');
    expect(confirmation).toHaveTextContent('82%');
    expect(confirmation).toHaveTextContent('Contiguous arrays support O(1) direct indexing.');
    expect(progressCallCount).toBeGreaterThanOrEqual(2);

    // Navigate to Learning Path (Recommendations) -> sees refreshed recommendation and notice
    fireEvent.click(screen.getByRole('button', { name: 'Learning Path' }));
    expect(
      await screen.findByText(/Recommendations updated after Arrays assessment/i)
    ).toBeInTheDocument();
    expect(await screen.findByText('Advanced Graph Traversal Practice')).toBeInTheDocument();
    expect(rankCallCount).toBeGreaterThanOrEqual(2);

    // Navigate to Verify Content & Profile & Settings (no Ping Backend Health for students)
    fireEvent.click(screen.getByRole('button', { name: /Verify Content/i }));
    expect(await screen.findByText('TrustLearn Claim & AI Fact Verifier')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Profile & Settings/i }));
    expect(await screen.findByText('Settings & Account')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Ping Backend Health/i })).not.toBeInTheDocument();
  });

  it('displays honest unavailable states instead of hardcoded metrics when assessments are empty', () => {
    const { container } = render(
      <>
        <HomeView
          studentId="STU_001"
          studentName="Aarav Sharma"
          masteryData={null}
          overallScore={0}
          assessments={[]}
          onNavigateTab={() => {}}
        />
        <PerformanceDashboard
          studentId="STU_001"
          studentNameFallback="Aarav Sharma"
          masteryData={null}
          overallScore={0}
          assessments={[]}
          onNavigateTab={() => {}}
        />
      </>
    );

    expect(container).not.toHaveTextContent('7h 24m');
    expect(container).not.toHaveTextContent('Problem Solving 78%');
    expect(container).not.toHaveTextContent('Mathematics 85%');
    expect(container).not.toHaveTextContent('Live SQLite Mastery Sync');
    expect(screen.getByText('Historical trend unavailable')).toBeInTheDocument();
    expect(screen.getByText('No topic assessments recorded yet')).toBeInTheDocument();
  });
});

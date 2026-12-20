import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SettingsView } from '../SettingsView';
import { RecommendationsView } from '../RecommendationsView';
vi.mock('../../services/api', async () => {
  const actual = await vi.importActual<typeof import('../../services/api')>(
    '../../services/api'
  );
  return {
    ...actual,
    fetchStudentGoals: vi.fn(),
    fetchStudentMastery: vi.fn(),
    upsertStudentGoal: vi.fn(),
    fetchRecommendationHistory: vi.fn(),
  };
});

import {
  fetchRecommendationHistory,
  fetchStudentGoals,
  fetchStudentMastery,
  upsertStudentGoal,
} from '../../services/api';

describe('PS-4 frontend integration', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('loads and creates a persisted learning goal', async () => {
    vi.mocked(fetchStudentGoals).mockResolvedValue({
      student_id: 'STU_001',
      goals: [],
    });
    vi.mocked(fetchStudentMastery).mockResolvedValue({
      student_id: 'STU_001',
      student_name: 'Aarav Sharma',
      programming_experience: 'beginner',
      learning_preference: 'visual',
      primary_weaknesses: ['TOPIC_001'],
      developing_topics: [],
      mastered_topics: [],
      topic_mastery: [
        {
          topic_id: 'TOPIC_001',
          topic_name: 'Arrays',
          assessment_score: 50,
          mastery_level: 'weakness',
          questions_attempted: 10,
          questions_correct: 5,
        },
      ],
    });
    vi.mocked(upsertStudentGoal).mockResolvedValue({
      student_id: 'STU_001',
      goals: [
        {
          goal_id: 1,
          student_id: 'STU_001',
          topic_id: 'TOPIC_001',
          topic_name: 'Arrays',
          target_score: 85,
          status: 'active',
          created_at: '2026-12-20T00:00:00+00:00',
          updated_at: '2026-12-20T00:00:00+00:00',
        },
      ],
    });

    render(
      <SettingsView
        studentId="STU_001"
        studentName="Aarav Sharma"
        userRole="student"
        username="stu001"
      />
    );

    await waitFor(() => expect(fetchStudentGoals).toHaveBeenCalledWith('STU_001'));
    await waitFor(() => expect(screen.getByText('Arrays')).toBeInTheDocument());

    await userEvent.clear(screen.getByLabelText('Target score'));
    await userEvent.type(screen.getByLabelText('Target score'), '85');
    await userEvent.click(screen.getByRole('button', { name: 'Save Goal' }));

    await waitFor(() =>
      expect(upsertStudentGoal).toHaveBeenCalledWith('STU_001', {
        topic_id: 'TOPIC_001',
        target_score: 85,
      })
    );
  });

  it('loads persisted recommendation history and clears stale data on switch', async () => {
    vi.mocked(fetchRecommendationHistory).mockResolvedValue({
      student_id: 'STU_001',
      total: 1,
      limit: 5,
      offset: 0,
      items: [
        {
          recommendation_id: 1,
          student_id: 'STU_001',
          generated_at: '2026-12-20T00:00:00+00:00',
          context_topic_id: 'TOPIC_001',
          top_k: 5,
          recommendations: [
            {
              content_id: 'CNT_001',
              title: 'Array Foundations',
              score: 0.9,
              reason: 'Weakness match',
            },
          ],
        },
      ],
    });

    const { rerender } = render(
      <RecommendationsView
        studentId="STU_001"
        rankingData={null}
        loading={false}
        error={null}
      />
    );

    await waitFor(() =>
      expect(screen.getByText('Array Foundations')).toBeInTheDocument()
    );

    rerender(
      <RecommendationsView
        studentId=""
        rankingData={null}
        loading={false}
        error={null}
      />
    );
    await waitFor(() =>
      expect(screen.queryByText('Array Foundations')).not.toBeInTheDocument()
    );
  });
});

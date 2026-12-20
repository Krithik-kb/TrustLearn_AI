import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { RecommendationsView } from '../RecommendationsView';
import { makeAllFormatRankingResponse, makeRankedResource } from '../../test/fixtures';

function deepFreeze<T>(obj: T): T {
  if (obj && typeof obj === 'object') {
    Object.freeze(obj);
    for (const key of Object.keys(obj as Record<string, unknown>)) {
      deepFreeze((obj as Record<string, unknown>)[key]);
    }
  }
  return obj;
}

describe('RecommendationsView', () => {
  it('renders recommendation cards with titles, ranks, trust badges, format badges, and policy banner', () => {
    const data = makeAllFormatRankingResponse();

    render(<RecommendationsView rankingData={data} loading={false} error={null} />);

    expect(screen.getByText(data.ranking_policy_summary)).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Stack LIFO Article' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Binary Search Interactive Tutorial' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Hashing Hands-On Practice' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Arrays Comprehensive Quiz' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Stacks Contradicted Video Lecture' })).toBeInTheDocument();

    expect(screen.getByText('High Trust (96.0/100)')).toBeInTheDocument();
    expect(screen.getByText('Moderate Trust (78.0/100)')).toBeInTheDocument();
    expect(screen.getByText('Claims Unavailable')).toBeInTheDocument();
    expect(screen.getByText('Contradiction Warning (12.0/100)')).toBeInTheDocument();
    expect(screen.getByText('Rank #1')).toBeInTheDocument();
    expect(screen.getByText('Rank #5')).toBeInTheDocument();
  });

  it('filters across all five content formats (article, video, quiz, tutorial, practice) and restores all formats', async () => {
    const user = userEvent.setup();
    const data = makeAllFormatRankingResponse();

    render(<RecommendationsView rankingData={data} loading={false} error={null} />);

    const formatSelect = screen.getByRole('combobox');

    const formatCases: Array<{ value: string; expectedTitle: string }> = [
      { value: 'article', expectedTitle: 'Stack LIFO Article' },
      { value: 'video', expectedTitle: 'Stacks Contradicted Video Lecture' },
      { value: 'quiz', expectedTitle: 'Arrays Comprehensive Quiz' },
      { value: 'tutorial', expectedTitle: 'Binary Search Interactive Tutorial' },
      { value: 'practice', expectedTitle: 'Hashing Hands-On Practice' },
    ];

    for (const tc of formatCases) {
      await user.selectOptions(formatSelect, tc.value);
      const headings = screen.getAllByRole('heading', { level: 3 });
      expect(headings).toHaveLength(1);
      expect(headings[0]).toHaveTextContent(tc.expectedTitle);
    }

    await user.selectOptions(formatSelect, 'all');
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(5);
  });

  it('preserves ranking scores, ranks, and underlying fixture data unchanged during filtering', async () => {
    const user = userEvent.setup();
    const frozenData = deepFreeze(makeAllFormatRankingResponse());
    const originalSnapshot = JSON.stringify(frozenData);

    render(<RecommendationsView rankingData={frozenData} loading={false} error={null} />);

    const formatSelect = screen.getByRole('combobox');

    // Filter down to the Rank #5 video item and verify rank/scores stay unchanged
    await user.selectOptions(formatSelect, 'video');
    expect(screen.getByRole('heading', { level: 3, name: 'Stacks Contradicted Video Lecture' })).toBeInTheDocument();
    expect(screen.getByText('Rank #5')).toBeInTheDocument();
    expect(screen.queryByText('Rank #1')).not.toBeInTheDocument();
    expect(screen.getByText('Contradiction Warning (12.0/100)')).toBeInTheDocument();
    expect(screen.getByText('85%')).toBeInTheDocument();

    // Filter back to all formats and verify original ranking data remains completely unmutated
    await user.selectOptions(formatSelect, 'all');
    expect(screen.getByText('Rank #1')).toBeInTheDocument();
    expect(screen.getByText('Rank #5')).toBeInTheDocument();
    expect(JSON.stringify(frozenData)).toBe(originalSnapshot);
  });

  it('shows empty filter state when no items match and restores full list via Show All Formats button', async () => {
    const user = userEvent.setup();
    const data = makeAllFormatRankingResponse();
    // Keep only article and tutorial items so video produces an empty filter state
    const subsetData = {
      ...data,
      ranked_resources: data.ranked_resources.slice(0, 2),
      total_candidates_evaluated: 2,
    };

    render(<RecommendationsView rankingData={subsetData} loading={false} error={null} />);

    const formatSelect = screen.getByRole('combobox');
    await user.selectOptions(formatSelect, 'video');

    expect(screen.getByText('No recommendations match the selected format (video).')).toBeInTheDocument();
    const resetButton = screen.getByRole('button', { name: 'Show All Formats' });
    await user.click(resetButton);

    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(2);
    expect(screen.getByRole('heading', { level: 3, name: 'Stack LIFO Article' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Binary Search Interactive Tutorial' })).toBeInTheDocument();
  });

  it('displays loading state consistently across Cards, Side-by-Side, and Decision Matrix views', async () => {
    const user = userEvent.setup();
    const data = makeAllFormatRankingResponse();

    render(<RecommendationsView rankingData={data} loading={true} error={null} />);

    const loadingText = /Evaluating candidate learning resources via PS-4 and PS-2 ranking engines/i;
    expect(screen.getByText(loadingText)).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 3, name: 'Stack LIFO Article' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Side-by-Side' }));
    expect(screen.getByText(loadingText)).toBeInTheDocument();
    expect(screen.queryByText('Controlled Side-by-Side Candidate Comparison')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Decision Matrix' }));
    expect(screen.getByText(loadingText)).toBeInTheDocument();
    expect(screen.queryByText('Two-Dimensional Recommendation Decision Model')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Cards' }));
    expect(screen.getByText(loadingText)).toBeInTheDocument();
  });

  it('displays error state consistently across Cards, Side-by-Side, and Decision Matrix views', async () => {
    const user = userEvent.setup();
    const data = makeAllFormatRankingResponse();

    render(
      <RecommendationsView
        rankingData={data}
        loading={false}
        error="Failed to connect to TrustLearn Ranking Engine."
      />
    );

    expect(screen.getByRole('heading', { level: 4, name: 'Recommendation Engine Notice' })).toBeInTheDocument();
    expect(screen.getByText('Failed to connect to TrustLearn Ranking Engine.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Side-by-Side' }));
    expect(screen.getByText('Failed to connect to TrustLearn Ranking Engine.')).toBeInTheDocument();
    expect(screen.queryByText('Controlled Side-by-Side Candidate Comparison')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Decision Matrix' }));
    expect(screen.getByText('Failed to connect to TrustLearn Ranking Engine.')).toBeInTheDocument();
    expect(screen.queryByText('Two-Dimensional Recommendation Decision Model')).not.toBeInTheDocument();
  });

  it('expands and collapses explainability independently per recommendation card without affecting siblings', async () => {
    const user = userEvent.setup();
    const data = {
      ...makeAllFormatRankingResponse(),
      ranked_resources: [
        makeRankedResource({
          rank: 1,
          content_id: 'CNT_002',
          title: 'First Recommendation',
          integration_detail: {
            ...makeRankedResource().integration_detail,
            personalization: {
              ...makeRankedResource().integration_detail.personalization,
              explanation: 'Unique explanation for first resource CNT_002.',
            },
          },
        }),
        makeRankedResource({
          rank: 2,
          content_id: 'CNT_004',
          title: 'Second Recommendation',
          content_type: 'tutorial',
          integration_detail: {
            ...makeRankedResource().integration_detail,
            content_id: 'CNT_004',
            title: 'Second Recommendation',
            personalization: {
              ...makeRankedResource().integration_detail.personalization,
              explanation: 'Unique explanation for second resource CNT_004.',
            },
          },
        }),
      ],
      total_candidates_evaluated: 2,
    };

    render(<RecommendationsView rankingData={data} loading={false} error={null} />);

    const toggleButtons = screen.getAllByRole('button', { name: /Why this recommendation\?/i });
    expect(toggleButtons).toHaveLength(2);
    expect(toggleButtons[0]).toHaveAttribute('aria-expanded', 'false');
    expect(toggleButtons[1]).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByText('Unique explanation for first resource CNT_002.')).not.toBeInTheDocument();
    expect(screen.queryByText('Unique explanation for second resource CNT_004.')).not.toBeInTheDocument();

    // Expand only the second recommendation
    await user.click(toggleButtons[1]);

    expect(toggleButtons[0]).toHaveAttribute('aria-expanded', 'false');
    expect(toggleButtons[1]).toHaveAttribute('aria-expanded', 'true');
    expect(screen.queryByText('Unique explanation for first resource CNT_002.')).not.toBeInTheDocument();
    expect(screen.getByText('Unique explanation for second resource CNT_004.')).toBeInTheDocument();
    expect(
      screen.getAllByRole('heading', { level: 4, name: /Decision Explanation & Multi-Engine Signal Audit/i })
    ).toHaveLength(1);

    // Also expand first recommendation and verify both can operate independently
    await user.click(toggleButtons[0]);
    expect(toggleButtons[0]).toHaveAttribute('aria-expanded', 'true');
    expect(toggleButtons[1]).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText('Unique explanation for first resource CNT_002.')).toBeInTheDocument();
    expect(screen.getByText('Unique explanation for second resource CNT_004.')).toBeInTheDocument();

    // Collapse second recommendation and verify first stays expanded
    await user.click(toggleButtons[1]);
    expect(toggleButtons[0]).toHaveAttribute('aria-expanded', 'true');
    expect(toggleButtons[1]).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByText('Unique explanation for first resource CNT_002.')).toBeInTheDocument();
    expect(screen.queryByText('Unique explanation for second resource CNT_004.')).not.toBeInTheDocument();
  });

  it('forwards Refresh and Scenario selection callbacks cleanly', async () => {
    const user = userEvent.setup();
    const onRefresh = vi.fn();
    const onSelectScenario = vi.fn();
    const data = makeAllFormatRankingResponse();

    render(
      <RecommendationsView
        rankingData={data}
        loading={false}
        error={null}
        onRefresh={onRefresh}
        scenarios={[
          { id: 's1', name: 'Scenario One' },
          { id: 's2', name: 'Scenario Two' },
        ]}
        selectedScenarioId="s1"
        onSelectScenario={onSelectScenario}
      />
    );

    await user.click(screen.getByRole('button', { name: 'Refresh' }));
    expect(onRefresh).toHaveBeenCalledTimes(1);

    const scenarioSelect = screen.getByDisplayValue('Scenario One');
    await user.selectOptions(scenarioSelect, 's2');
    expect(onSelectScenario).toHaveBeenCalledWith('s2');
  });

  it('switches cleanly between Cards, Side-by-Side, and Decision Matrix views when data is loaded', async () => {
    const user = userEvent.setup();
    const data = makeAllFormatRankingResponse();

    render(<RecommendationsView rankingData={data} loading={false} error={null} />);

    await user.click(screen.getByRole('button', { name: 'Side-by-Side' }));
    expect(
      screen.getByRole('heading', { level: 3, name: 'Controlled Side-by-Side Candidate Comparison' })
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Decision Matrix' }));
    expect(
      screen.getByRole('heading', { level: 3, name: 'Two-Dimensional Recommendation Decision Model' })
    ).toBeInTheDocument();
  });
});

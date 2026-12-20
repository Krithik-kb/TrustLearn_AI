import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { Sidebar } from '../Sidebar';
import { TrustLearnIllustration } from '../illustrations/TrustLearnIllustration';
import { FloatingAssistant } from '../FloatingAssistant';
import { StreakCard } from '../StreakCard';

describe('TrustLearn Redesign Shell & Modular Illustrations', () => {
  it('renders grouped sidebar navigation and toggles desktop collapse state', () => {
    const onSelectTab = vi.fn();
    render(
      <Sidebar
        activeTab="home"
        onSelectTab={onSelectTab}
        userRole="student"
        studentName="Aarav Sharma"
        studentMeta="STU_001 • student"
        overallScore={78}
      />
    );

    expect(screen.getByText('Main')).toBeInTheDocument();
    expect(screen.getByText('Trust & Verification')).toBeInTheDocument();
    expect(screen.getByText('Insights')).toBeInTheDocument();
    expect(screen.getByText('Account')).toBeInTheDocument();

    const collapseBtn = screen.getByRole('button', { name: 'Collapse sidebar' });
    fireEvent.click(collapseBtn);
    expect(screen.getByRole('button', { name: 'Expand sidebar' })).toBeInTheDocument();
    expect(screen.queryByText('Main')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Verify Content' }));
    expect(onSelectTab).toHaveBeenCalledWith('verify');
  });

  it('renders modular 2D illustration placeholders with GLB-ready attributes', () => {
    const { container } = render(
      <div>
        <TrustLearnIllustration slot="learning" />
        <TrustLearnIllustration slot="verification" />
        <TrustLearnIllustration slot="recommendations" />
        <TrustLearnIllustration slot="achievements" />
        <TrustLearnIllustration slot="assistant" modelSrc="/models/tutor.glb" />
      </div>
    );

    expect(container.querySelector('[data-3d-slot="learning"]')).toHaveAttribute(
      'data-asset-type',
      '2d-placeholder-glb-ready'
    );
    expect(container.querySelector('[data-3d-slot="assistant"]')).toHaveAttribute(
      'data-asset-type',
      'glb-configured'
    );
  });

  it('renders floating AI assistant launcher and toggles panel open and closed', () => {
    const onToggle = vi.fn();
    const onClose = vi.fn();
    const { rerender } = render(
      <FloatingAssistant
        open={false}
        onToggle={onToggle}
        onClose={onClose}
        studentId="STU_001"
        studentName="Aarav Sharma"
        topics={[]}
        messages={[]}
        loadingHistory={false}
        sending={false}
        error={null}
        onRetryHistory={() => {}}
        onSendMessage={async () => {}}
        onClearConversation={async () => {}}
      />
    );

    const launcher = screen.getByRole('button', { name: 'AI Assistant' });
    fireEvent.click(launcher);
    expect(onToggle).toHaveBeenCalledTimes(1);

    rerender(
      <FloatingAssistant
        open={true}
        onToggle={onToggle}
        onClose={onClose}
        studentId="STU_001"
        studentName="Aarav Sharma"
        topics={[]}
        messages={[]}
        loadingHistory={false}
        sending={false}
        error={null}
        onRetryHistory={() => {}}
        onSendMessage={async () => {}}
        onClearConversation={async () => {}}
      />
    );

    expect(screen.getByLabelText('TrustLearn Floating AI Assistant')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Close AI Assistant' }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('renders StreakCard with animated flame, 7-day tracker, today status, and honest zero state', () => {
    const { rerender } = render(
      <StreakCard
        streakData={{
          student_id: 'STU_001',
          current_streak: 4,
          longest_streak: 7,
          completed_today: true,
          active_days_last_7: 5,
          total_active_days: 9,
          timezone: 'Asia/Kolkata',
          qualifying_activities: ['lesson_started', 'assessment_submitted'],
          last_7_days: [
            { date: '2026-12-13', day_label: 'Sun', active: true, is_today: false },
            { date: '2026-12-14', day_label: 'Mon', active: false, is_today: false },
            { date: '2026-12-15', day_label: 'Tue', active: false, is_today: false },
            { date: '2026-12-16', day_label: 'Wed', active: true, is_today: false },
            { date: '2026-12-17', day_label: 'Thu', active: true, is_today: false },
            { date: '2026-12-18', day_label: 'Fri', active: true, is_today: false },
            { date: '2026-12-19', day_label: 'Sat', active: true, is_today: true },
          ],
          motivational_message: '4 days strong! Consistent daily practice locks in long-term mastery.',
        }}
      />
    );

    expect(screen.getByTestId('learning-streak-card')).toBeInTheDocument();
    expect(screen.getByText('4 Days')).toBeInTheDocument();
    expect(screen.getByText('7d')).toBeInTheDocument();
    expect(screen.getByText('Completed Today')).toBeInTheDocument();
    expect(screen.getByText('5 / 7 active days')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /Animated burning learning streak flame/i })).toBeInTheDocument();

    rerender(
      <StreakCard
        streakData={{
          student_id: 'STU_001',
          current_streak: 0,
          longest_streak: 0,
          completed_today: false,
          active_days_last_7: 0,
          total_active_days: 0,
          timezone: 'UTC',
          qualifying_activities: [],
          last_7_days: [],
          motivational_message: 'Start your learning streak today — complete a lesson or quiz to light the flame!',
        }}
      />
    );

    expect(screen.getByText('0 Days')).toBeInTheDocument();
    expect(screen.getByText('Pending Today')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /Idle streak flame/i })).toBeInTheDocument();
  });
});

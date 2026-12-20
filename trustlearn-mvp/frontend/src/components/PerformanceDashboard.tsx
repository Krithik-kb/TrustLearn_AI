import React, { useState } from 'react';
import { RecentActivityCard } from './RecentActivityCard';
import { StreakCard } from './StreakCard';
import type { NavTab } from './Sidebar';
import type {
  AssessmentRecordV1,
  EngagementEventItemV1,
  LearningProgressItemV1,
  MasteryResponse,
  StudentStreakResponseV1,
} from '../types/api';

interface PerformanceDashboardProps {
  studentId?: string;
  studentNameFallback?: string;
  masteryData: MasteryResponse | null;
  masteryError?: string | null;
  onRetryMastery?: () => void;
  overallScore: number;
  searchTerm?: string;
  progressItems?: LearningProgressItemV1[];
  assessments?: AssessmentRecordV1[];
  engagementEvents?: EngagementEventItemV1[];
  loadingEvents?: boolean;
  eventsError?: string | null;
  onRetryEvents?: () => void;
  streakData?: StudentStreakResponseV1 | null;
  streakLoading?: boolean;
  streakError?: string | null;
  onRetryStreak?: () => void;
  onNavigateTab: (tab: NavTab) => void;
}

export const PerformanceDashboard: React.FC<PerformanceDashboardProps> = ({
  studentId = '',
  studentNameFallback = '',
  masteryData,
  masteryError = null,
  onRetryMastery,
  overallScore,
  searchTerm = '',
  assessments = [],
  engagementEvents = [],
  loadingEvents = false,
  eventsError = null,
  onRetryEvents,
  streakData = null,
  streakLoading = false,
  streakError = null,
  onRetryStreak,
  onNavigateTab,
}) => {
  const [tierFilter, setTierFilter] = useState<'all' | 'mastery' | 'developing' | 'weakness'>('all');
  const [expandedTopicId, setExpandedTopicId] = useState<string | null>(null);

  const studentName = masteryData?.student_name || studentNameFallback || studentId || 'Student';
  const topics = masteryData?.topic_mastery || [];
  const masteredCount = masteryData?.mastered_topics.length ?? 0;
  const developingCount = masteryData?.developing_topics.length ?? 0;
  const weakCount = masteryData?.primary_weaknesses.length ?? 0;

  const weakTopicItems = topics.filter((t) => t.mastery_level === 'weakness' || t.assessment_score < 60);
  const query = searchTerm.trim().toLowerCase();
  const filteredTopics = topics.filter((t) => {
    const matchesTier = tierFilter === 'all' || t.mastery_level === tierFilter;
    const matchesSearch =
      !query ||
      t.topic_name.toLowerCase().includes(query) ||
      t.topic_id.toLowerCase().includes(query);
    return matchesTier && matchesSearch;
  });

  const trendAssessments = [...assessments].slice(0, 6).reverse();
  const hasTrend = trendAssessments.length >= 2;

  return (
    <div
      className="tab-page p-gutter-md lg:p-gutter-lg max-w-[1440px] w-full mx-auto flex flex-col gap-gutter-lg"
      id="tab-performance"
    >
      {masteryError && (
        <div className="p-4 bg-light-error-container border border-light-error rounded-lg text-light-on-error-container text-xs flex items-center justify-between gap-4">
          <span>
            <strong>Student Mastery Unavailable:</strong> {masteryError}
          </span>
          {onRetryMastery && (
            <button
              type="button"
              onClick={onRetryMastery}
              className="px-3 py-1 bg-light-error text-light-on-error rounded-md font-bold cursor-pointer shrink-0"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-gutter-md">
        <div>
          <h1 className="font-display text-display-lg-mobile md:text-display-lg text-light-on-surface">
            My Progress &amp; Analytics
          </h1>
          <p className="font-body text-body-lg text-light-on-surface-variant">
            <span>Welcome back, {studentName}!</span> Recorded mastery scores, prerequisite gaps, and assessment history.
          </p>
        </div>
      </div>

      <StreakCard
        streakData={streakData}
        loading={streakLoading}
        error={streakError}
        onRetry={onRetryStreak}
      />

      {/* Top Summary Row */}
      <section className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-gutter-md">
        <div className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-1">
          <span className="font-label text-label-md text-light-on-surface-variant">Overall Mastery Score</span>
          <span className="font-headline text-headline-lg text-light-primary tabular-nums">{overallScore}%</span>
          <span className="font-body text-body-md text-light-on-surface-variant">
            {overallScore >= 80 ? 'Mastery (80%+)' : overallScore >= 60 ? 'Developing (60% – 79.9%)' : 'Needs Focus (<60%)'}
          </span>
        </div>
        <div className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-1">
          <span className="font-label text-label-md text-light-on-surface-variant">Mastered Topics (80%+)</span>
          <span className="font-headline text-headline-lg text-status-green tabular-nums">{masteredCount}</span>
          <span className="font-body text-body-md text-light-on-surface-variant">
            {topics.length > 0 ? `${Math.round((masteredCount / topics.length) * 100)}% of tracked topics` : 'No topics tracked'}
          </span>
        </div>
        <div className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-1">
          <span className="font-label text-label-md text-light-on-surface-variant">Developing Topics</span>
          <span className="font-headline text-headline-lg text-status-purple tabular-nums">{developingCount}</span>
          <span className="font-body text-body-md text-light-on-surface-variant">60% – 79.9% range</span>
        </div>
        <div className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-1">
          <span className="font-label text-label-md text-light-on-surface-variant">Weak Topics (&lt;60%)</span>
          <span className="font-headline text-headline-lg text-status-orange tabular-nums">{weakCount}</span>
          <span className="font-body text-body-md text-light-on-surface-variant">Targeted practice recommended</span>
        </div>
      </section>

      {/* Compact Assessment History & Progress + Prerequisite Gaps */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg">
        <section className="lg:col-span-7 bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-headline text-headline-md text-light-on-surface">
                Assessment History &amp; Progress
              </h2>
              <p className="font-body text-body-md text-light-on-surface-variant">
                {hasTrend
                  ? 'Progression across your most recent topic assessments.'
                  : 'Track your quiz scores and topic mastery updates over time.'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('assessments')}
              className="px-3 py-1.5 rounded-md bg-light-surface-container text-light-primary font-label text-label-md hover:bg-light-primary hover:text-light-on-primary transition-colors cursor-pointer"
            >
              Take Assessment
            </button>
          </div>

          {hasTrend ? (
            <svg viewBox="0 0 600 200" className="w-full h-48 overflow-visible" role="img" aria-label="Recorded performance chart">
              <line x1="48" y1="25" x2="580" y2="25" stroke="#E2E8F0" strokeDasharray="4 4" />
              <line x1="48" y1="85" x2="580" y2="85" stroke="#E2E8F0" strokeDasharray="4 4" />
              <line x1="48" y1="145" x2="580" y2="145" stroke="#E2E8F0" strokeDasharray="4 4" />
              <text x="38" y="29" textAnchor="end" fill="#5D6D82" fontSize="11">100%</text>
              <text x="38" y="89" textAnchor="end" fill="#5D6D82" fontSize="11">50%</text>
              <text x="38" y="149" textAnchor="end" fill="#5D6D82" fontSize="11">0%</text>
              {(() => {
                const pts = trendAssessments.map((a, idx) => {
                  const x = 80 + (idx * 470) / Math.max(1, trendAssessments.length - 1);
                  const y = 145 - (a.assessment_score / 100) * 120;
                  return { x, y, a };
                });
                const d = pts.map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
                return (
                  <>
                    <path d={d} fill="none" stroke="#1B558B" strokeWidth="3" strokeLinecap="round" />
                    {pts.map((p) => (
                      <g key={p.a.assessment_id}>
                        <circle cx={p.x} cy={p.y} r="5" fill="#0F766E" stroke="#FFFFFF" strokeWidth="2" />
                        <text x={p.x} y="176" textAnchor="middle" fill="#5D6D82" fontSize="10">
                          {p.a.topic_id} ({Math.round(p.a.assessment_score)}%)
                        </text>
                      </g>
                    ))}
                  </>
                );
              })()}
            </svg>
          ) : assessments.length === 1 ? (
            <div className="bg-light-surface-container-low rounded-lg border border-light-outline-variant p-gutter-md flex items-center justify-between gap-3">
              <div>
                <p className="font-title text-title-sm text-light-on-surface">
                  Latest: {assessments[0].topic_name || assessments[0].topic_id} — {assessments[0].assessment_score.toFixed(1)}%
                </p>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  Complete one more topic assessment to unlock your score progression chart.
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-full bg-light-surface-container text-light-primary font-mono text-mono-sm">
                1 recorded
              </span>
            </div>
          ) : (
            <div className="bg-light-surface-container-low rounded-lg border border-light-outline-variant p-gutter-md flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="space-y-0.5">
                <p className="font-title text-title-sm text-light-on-surface">
                  No topic assessments recorded yet
                </p>
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  Submit at least 2 assessments in Practice &amp; Assessments to view your progress trend.
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-full bg-light-surface border border-light-outline-variant text-light-outline font-label text-label-sm shrink-0">
                0 recorded
              </span>
            </div>
          )}
        </section>

        {/* Prerequisite Gaps & Recent Activity */}
        <div className="lg:col-span-5 flex flex-col gap-gutter-lg">
          <section className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
            <h2 className="font-headline text-headline-md text-light-on-surface">
              Prerequisite Gaps &amp; Actions
            </h2>
            {weakTopicItems.length > 0 ? (
              <div className="flex flex-col gap-2">
                {weakTopicItems.slice(0, 3).map((wt) => (
                  <div
                    key={wt.topic_id}
                    className="p-3 rounded-md bg-status-orange-container text-on-status-orange-container flex items-center justify-between gap-2"
                  >
                    <span className="font-label text-label-lg">{wt.topic_name}</span>
                    <span className="font-mono text-mono-sm tabular-nums">
                      {wt.assessment_score.toFixed(1)}%
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="font-body text-body-md text-light-on-surface-variant">
                No weak topics below 60% recorded for this student.
              </p>
            )}
            <button
              type="button"
              onClick={() => onNavigateTab('learning')}
              className="self-start inline-flex items-center gap-1.5 font-label text-label-lg text-light-primary hover:underline cursor-pointer"
            >
              <span>Open in My Learning</span>
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                arrow_forward
              </span>
            </button>
          </section>

          <RecentActivityCard
            events={engagementEvents}
            loading={loadingEvents}
            error={eventsError}
            onRetry={onRetryEvents}
            onViewAll={() => onNavigateTab('learning')}
          />
        </div>
      </div>

      {/* Topic-Level Mastery Breakdown */}
      <section className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-md">
          <h2 className="font-headline text-headline-md text-light-on-surface">
            Topic-Level Mastery Breakdown
          </h2>
          <div className="flex flex-wrap items-center gap-2" role="tablist">
            {(
              [
                ['all', 'All Topics'],
                ['mastery', 'Mastered'],
                ['developing', 'Developing'],
                ['weakness', 'Weak'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTierFilter(key)}
                className={`px-3.5 py-1.5 rounded-full font-label text-label-md transition-colors cursor-pointer ${
                  tierFilter === key
                    ? 'bg-light-primary text-light-on-primary'
                    : 'bg-light-surface-variant text-light-on-surface-variant hover:bg-light-surface-container'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {filteredTopics.length === 0 ? (
          <p className="font-body text-body-md text-light-on-surface-variant py-4 text-center">
            No topic mastery records match the current filter.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
            {filteredTopics.map((t) => {
              const isMastery = t.mastery_level === 'mastery';
              const isDev = t.mastery_level === 'developing';
              const badgeCls = isMastery
                ? 'bg-status-green-container text-on-status-green-container'
                : isDev
                  ? 'bg-status-purple-container text-on-status-purple-container'
                  : 'bg-status-orange-container text-on-status-orange-container';
              const barCls = isMastery
                ? 'bg-status-green'
                : isDev
                  ? 'bg-status-purple'
                  : 'bg-status-orange';
              const isExpanded = expandedTopicId === t.topic_id;

              return (
                <article
                  key={t.topic_id}
                  className="p-gutter-md rounded-lg bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-title text-title-md text-light-on-surface">{t.topic_name}</h3>
                      <p className="font-label text-label-md text-light-on-surface-variant">{t.topic_id}</p>
                    </div>
                    <span className={`px-2.5 py-0.5 rounded-full font-label text-label-sm shrink-0 ${badgeCls}`}>
                      {isMastery ? 'Mastery' : isDev ? 'Developing' : 'Needs Improvement'}
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="flex-1 h-2 rounded-full bg-light-surface-variant overflow-hidden">
                      <div className={`h-full rounded-full ${barCls}`} style={{ width: `${t.assessment_score}%` }} />
                    </div>
                    <span className="font-mono text-mono-sm text-light-on-surface tabular-nums">
                      {t.assessment_score.toFixed(1)}%
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setExpandedTopicId(isExpanded ? null : t.topic_id)}
                    className="self-start font-label text-label-md text-light-primary hover:underline cursor-pointer"
                  >
                    {isExpanded ? 'Hide diagnostic details' : 'Toggle diagnostic details'}
                  </button>
                  {isExpanded && (
                    <div className="p-2.5 rounded-md bg-light-surface border border-light-outline-variant font-body text-body-md text-light-on-surface-variant">
                      Questions correct: {t.questions_correct} / {t.questions_attempted}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* Real Assessment History Table */}
      <section className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
        <h2 className="font-headline text-headline-md text-light-on-surface">Assessment History</h2>
        {assessments.length === 0 ? (
          <p className="font-body text-body-md text-light-on-surface-variant">
            No assessment submissions recorded yet for this student.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-light-outline-variant text-light-on-surface-variant font-label text-label-md">
                  <th className="py-3 pr-4">Topic</th>
                  <th className="py-3 pr-4">Submitted</th>
                  <th className="py-3 pr-4">Assessment Score</th>
                  <th className="py-3">Mastery Update</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-light-outline-variant font-body text-body-md text-light-on-surface">
                {assessments.map((a) => (
                  <tr key={a.assessment_id}>
                    <td className="py-3 pr-4 font-label text-label-lg">{a.topic_name}</td>
                    <td className="py-3 pr-4 text-light-on-surface-variant">
                      {new Date(a.submitted_at).toLocaleString()}
                    </td>
                    <td className="py-3 pr-4 font-mono text-mono-sm tabular-nums">
                      {a.assessment_score.toFixed(1)}% ({a.questions_correct}/{a.questions_attempted})
                    </td>
                    <td className="py-3">
                      <span className="px-2.5 py-0.5 rounded-full bg-light-surface-container text-light-primary font-label text-label-sm">
                        {a.previous_mastery_score !== null && a.previous_mastery_score !== undefined
                          ? `${a.previous_mastery_score.toFixed(1)}% → `
                          : ''}
                        {a.updated_mastery_score.toFixed(1)}% ({a.updated_mastery_level})
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};

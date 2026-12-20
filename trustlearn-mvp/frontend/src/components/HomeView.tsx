import React from 'react';
import type { NavTab } from './Sidebar';
import { StreakCard } from './StreakCard';
import { TrustLearnIllustration } from './illustrations/TrustLearnIllustration';
import type {
  AssessmentRecordV1,
  EngagementEventItemV1,
  LearningProgressItemV1,
  MasteryResponse,
  RankingResponse,
  StudentStreakResponseV1,
} from '../types/api';

interface HomeViewProps {
  studentId?: string;
  studentName?: string;
  masteryData?: MasteryResponse | null;
  overallScore?: number;
  progressItems?: LearningProgressItemV1[];
  assessments?: AssessmentRecordV1[];
  rankingData?: RankingResponse | null;
  engagementEvents?: EngagementEventItemV1[];
  streakData?: StudentStreakResponseV1 | null;
  streakLoading?: boolean;
  streakError?: string | null;
  onRetryStreak?: () => void;
  onNavigateTab: (tab: NavTab) => void;
}

const EVENT_LABELS: Record<string, string> = {
  content_viewed: 'Viewed content',
  content_started: 'Started lesson',
  content_completed: 'Completed lesson',
  bookmark_added: 'Bookmarked resource',
  quiz_attempted: 'Submitted assessment',
  recommendation_clicked: 'Opened recommendation',
};

export const HomeView: React.FC<HomeViewProps> = ({
  studentId = '',
  studentName = '',
  masteryData = null,
  overallScore = 0,
  progressItems = [],
  assessments = [],
  rankingData = null,
  engagementEvents = [],
  streakData = null,
  streakLoading = false,
  streakError = null,
  onRetryStreak,
  onNavigateTab,
}) => {
  const topics = masteryData?.topic_mastery || [];
  const masteredCount = masteryData?.mastered_topics.length ?? 0;
  const developingCount = masteryData?.developing_topics.length ?? 0;
  const weakCount = masteryData?.primary_weaknesses.length ?? 0;
  const firstName = (masteryData?.student_name || studentName || studentId || 'Student').split(' ')[0];

  const sortedByScore = [...topics].sort((a, b) => a.assessment_score - b.assessment_score);
  const focusTopic = sortedByScore[0] || null;
  const strongestTopic = sortedByScore.length > 0 ? sortedByScore[sortedByScore.length - 1] : null;
  const completedLessons = progressItems.filter((p) => p.status === 'completed').length;
  const inProgressLessons = progressItems.filter((p) => p.status === 'in_progress');

  const avgAssessmentScore =
    assessments.length > 0
      ? (assessments.reduce((acc, a) => acc + a.assessment_score, 0) / assessments.length).toFixed(1)
      : null;

  const trendAssessments = [...assessments].slice(0, 6).reverse();
  const hasTrend = trendAssessments.length >= 2;

  const topRecs = (rankingData?.ranked_resources || []).slice(0, 3);

  return (
    <div
      className="tab-page p-4 lg:p-7 max-w-[1440px] w-full mx-auto flex flex-col gap-6"
      id="tab-home"
    >
      {/* Welcome & Continue Learning Hero */}
      <section className="bg-white rounded-2xl border border-[#E2D9CE] card-shadow p-6 lg:p-7 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        <div className="lg:col-span-8 flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-3 py-1 rounded-full bg-[#EDF7FF] text-[#153F34] border border-[#D6E8F8] text-xs font-semibold">
              Adaptive Learning Active
            </span>
            <span className="px-3 py-1 rounded-full bg-[#FAF0DC] text-[#6E4B10] border border-[#E9BD72]/60 text-xs font-semibold">
              Verified Evidence Engine
            </span>
          </div>

          <div>
            <h1 className="text-2xl md:text-3xl font-extrabold tracking-tight text-[#25332F]">
              Welcome back, {firstName}
            </h1>
            <p className="text-[15px] text-[#7A8984] mt-1 max-w-2xl">
              {focusTopic
                ? `Your priority focus is ${focusTopic.topic_name} (${focusTopic.assessment_score.toFixed(1)}%). Complete a module or submit an assessment to update your mastery profile.`
                : 'Explore verified study modules, check AI claims against primary sources, and track your topic mastery.'}
            </p>
          </div>

          <div className="bg-[#EDF7FF] rounded-xl border border-[#D6E8F8] p-4 flex flex-col gap-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-bold text-[#25332F]">
                {focusTopic ? `Current Focus: ${focusTopic.topic_name}` : 'Overall Curriculum Mastery'}
              </span>
              <span className="font-mono text-sm font-bold text-[#153F34] tabular-nums">
                {focusTopic ? `${focusTopic.assessment_score.toFixed(1)}%` : `${overallScore}%`}
              </span>
            </div>
            <div className="w-full h-2.5 rounded-full bg-white border border-[#D6E8F8] overflow-hidden">
              <div
                className="h-full rounded-full bg-[#153F34] transition-all duration-300"
                style={{
                  width: `${Math.min(100, Math.max(0, focusTopic ? focusTopic.assessment_score : overallScore))}%`,
                }}
              />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <span className="text-xs font-medium text-[#52625D]">
                {completedLessons} lesson(s) completed · {assessments.length} assessment(s) logged
              </span>
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => onNavigateTab('learning')}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#153F34] text-white text-xs font-semibold hover:bg-[#1E5647] transition-colors cursor-pointer shadow-sm"
                >
                  <span>Continue Learning</span>
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    arrow_forward
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => onNavigateTab('verify')}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-[#E2D9CE] text-[#153F34] text-xs font-semibold hover:bg-[#FFF5ED] transition-colors cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[16px] text-[#153F34]" aria-hidden="true">
                    verified_user
                  </span>
                  <span>Verify a Claim</span>
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Modular 2D Illustration Placeholder (GLB/GLTF ready) */}
        <div className="lg:col-span-4 flex flex-col items-center justify-center">
          <div className="w-full max-w-[270px] rounded-2xl bg-[#EDF7FF] border border-[#D6E8F8] p-5 flex flex-col items-center justify-center gap-2.5 text-center">
            <TrustLearnIllustration slot="learning" size="lg" />
            <span className="font-mono text-[11px] font-semibold text-[#153F34] bg-white px-3 py-1 rounded-full border border-[#D6E8F8]">
              Adaptive Knowledge Hub
            </span>
          </div>
        </div>
      </section>

      {/* Student Learning Streak (Top Dashboard Card) */}
      <StreakCard
        streakData={streakData}
        loading={streakLoading}
        error={streakError}
        onRetry={onRetryStreak}
      />

      {/* Learning Statistics */}
      <section aria-label="Overview Metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        <article className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] p-4 flex flex-col justify-between gap-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#52625D]">Overall Mastery</span>
            <span className="w-8 h-8 rounded-lg bg-[#153F34] text-white flex items-center justify-center material-symbols-outlined text-[18px]">
              school
            </span>
          </div>
          <p className="text-2xl font-extrabold text-[#25332F] tabular-nums">{overallScore}%</p>
          <span className="text-xs font-semibold text-[#153F34]">
            {overallScore >= 80 ? 'Mastery Tier' : overallScore >= 60 ? 'Developing Tier' : 'Needs Focus'}
          </span>
        </article>

        <article className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] p-4 flex flex-col justify-between gap-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#52625D]">Topics Mastered</span>
            <span className="w-8 h-8 rounded-lg bg-[#FAF0DC] text-[#6E4B10] border border-[#E9BD72]/60 flex items-center justify-center material-symbols-outlined text-[18px]">
              check_circle
            </span>
          </div>
          <p className="text-2xl font-extrabold text-[#25332F] tabular-nums">{masteredCount}</p>
          <span className="text-xs font-semibold text-[#153F34]">80% and above</span>
        </article>

        <article className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] p-4 flex flex-col justify-between gap-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#52625D]">Developing</span>
            <span className="w-8 h-8 rounded-lg bg-white text-[#153F34] border border-[#D6E8F8] flex items-center justify-center material-symbols-outlined text-[18px]">
              trending_up
            </span>
          </div>
          <p className="text-2xl font-extrabold text-[#25332F] tabular-nums">{developingCount}</p>
          <span className="text-xs font-semibold text-[#52625D]">60% – 79.9%</span>
        </article>

        <article className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] p-4 flex flex-col justify-between gap-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#52625D]">Needs Focus</span>
            <span className="w-8 h-8 rounded-lg bg-[#FAF0DC] text-[#6E4B10] border border-[#E9BD72]/60 flex items-center justify-center material-symbols-outlined text-[18px]">
              priority_high
            </span>
          </div>
          <p className="text-2xl font-extrabold text-[#25332F] tabular-nums">{weakCount}</p>
          <span className="text-xs font-semibold text-[#6E4B10]">Below 60%</span>
        </article>

        <article className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] p-4 flex flex-col justify-between gap-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#52625D]">Assessments Logged</span>
            <span className="w-8 h-8 rounded-lg bg-white text-[#153F34] border border-[#D6E8F8] flex items-center justify-center material-symbols-outlined text-[18px]">
              assignment_turned_in
            </span>
          </div>
          <p className="text-2xl font-extrabold text-[#25332F] tabular-nums">{assessments.length}</p>
          <span className="text-xs font-medium text-[#7A8984]">
            {avgAssessmentScore ? `Avg score ${avgAssessmentScore}%` : 'No submissions yet'}
          </span>
        </article>
      </section>

      {/* Main Trend & Recommendations Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Learning Performance Trend */}
        <section className="lg:col-span-7 bg-white rounded-2xl border border-[#E2D9CE] card-shadow p-6 flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold text-[#25332F]">Learning Performance Trend</h2>
              <p className="text-xs text-[#7A8984]">
                Recorded assessment scores from SQLite persistence
              </p>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-[#EDF7FF] text-[#153F34] border border-[#D6E8F8] text-[11px] font-semibold">
              Verified Records
            </span>
          </div>

          {hasTrend ? (
            <div className="w-full pt-2">
              <svg viewBox="0 0 600 200" className="w-full h-48 overflow-visible" role="img" aria-label="Assessment score trend">
                <line x1="48" y1="20" x2="580" y2="20" stroke="#E2D9CE" strokeDasharray="4 4" />
                <line x1="48" y1="85" x2="580" y2="85" stroke="#E2D9CE" strokeDasharray="4 4" />
                <line x1="48" y1="150" x2="580" y2="150" stroke="#E2D9CE" strokeDasharray="4 4" />
                <text x="38" y="24" textAnchor="end" fill="#7A8984" fontSize="11">100%</text>
                <text x="38" y="89" textAnchor="end" fill="#7A8984" fontSize="11">50%</text>
                <text x="38" y="154" textAnchor="end" fill="#7A8984" fontSize="11">0%</text>
                {(() => {
                  const pts = trendAssessments.map((a, idx) => {
                    const x = 80 + (idx * 470) / Math.max(1, trendAssessments.length - 1);
                    const y = 150 - (a.assessment_score / 100) * 130;
                    return { x, y, a };
                  });
                  const d = pts.map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
                  return (
                    <>
                      <path d={d} fill="none" stroke="#153F34" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
                      {pts.map((p) => (
                        <g key={p.a.assessment_id}>
                          <circle cx={p.x} cy={p.y} r="5" fill="#E9BD72" stroke="#153F34" strokeWidth="2" />
                          <text x={p.x} y="178" textAnchor="middle" fill="#7A8984" fontSize="10">
                            {p.a.topic_id} ({Math.round(p.a.assessment_score)}%)
                          </text>
                        </g>
                      ))}
                    </>
                  );
                })()}
              </svg>
            </div>
          ) : (
            <div className="bg-[#FFF5ED] rounded-xl border border-dashed border-[#E2D9CE] p-6 text-center flex flex-col items-center gap-2">
              <span className="material-symbols-outlined text-[28px] text-[#7A8984]" aria-hidden="true">
                info
              </span>
              <p className="text-sm font-bold text-[#25332F]">Historical trend unavailable</p>
              <p className="text-xs text-[#7A8984] max-w-md">
                No longitudinal assessment time-series is recorded yet ({assessments.length} assessment logged). Complete at least 2 assessments in My Learning to plot your real progression.
              </p>
            </div>
          )}
        </section>

        {/* Recommended Learning Content */}
        <section className="lg:col-span-5 bg-white rounded-2xl border border-[#E2D9CE] card-shadow p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-3">
              <TrustLearnIllustration slot="recommendations" size="sm" />
              <div>
                <h2 className="text-lg font-bold text-[#25332F]">Recommended Next Steps</h2>
                <p className="text-xs text-[#7A8984]">Personalized &amp; TrustScore verified</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('recommendations')}
              className="text-xs font-bold text-[#153F34] hover:underline cursor-pointer shrink-0"
            >
              See all
            </button>
          </div>
          {topRecs.length > 0 ? (
            <div className="flex flex-col gap-2.5">
              {topRecs.map((rec) => (
                <div
                  key={rec.content_id}
                  className="p-3 rounded-xl bg-[#EDF7FF] border border-[#D6E8F8] flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-[#25332F] truncate">{rec.title}</p>
                    <p className="text-[11px] text-[#52625D] mt-0.5">
                      {rec.topic_name} · Match {Math.round(rec.personalization_score * 100)}%
                    </p>
                  </div>
                  <span className="px-2.5 py-1 rounded-full bg-white text-[#153F34] border border-[#D6E8F8] font-mono text-[11px] font-bold shrink-0">
                    Trust {rec.trust_score.toFixed(0)}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#7A8984]">
              No recommendations loaded yet for this student.
            </p>
          )}
        </section>
      </div>

      {/* Bottom Row: Learning Progress, Recent Activity, and Achievements */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-4 bg-white rounded-2xl border border-[#E2D9CE] card-shadow p-6 flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#25332F]">Learning Progress</h2>
            <button
              type="button"
              onClick={() => onNavigateTab('learning')}
              className="text-xs font-semibold text-[#153F34] hover:underline cursor-pointer"
            >
              Open modules
            </button>
          </div>
          {inProgressLessons.length > 0 || completedLessons > 0 ? (
            <div className="flex flex-col gap-2.5">
              {progressItems.slice(0, 3).map((item) => (
                <div
                  key={item.content_id}
                  className="p-3 rounded-xl bg-[#EDF7FF] border border-[#D6E8F8] flex flex-col gap-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-[#25332F] truncate">{item.content_title}</span>
                    <span className="font-mono text-[11px] font-bold text-[#153F34] shrink-0">
                      {Math.round(item.progress_percent)}%
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-white overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[#153F34]"
                      style={{ width: `${Math.min(100, Math.max(0, item.progress_percent))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#7A8984]">
              No lessons started yet. Start a module in My Learning to track progress.
            </p>
          )}
        </section>

        <section className="lg:col-span-4 bg-white rounded-2xl border border-[#E2D9CE] card-shadow p-6 flex flex-col gap-3">
          <h2 className="text-base font-bold text-[#25332F]">Recent Learning Activity</h2>
          {engagementEvents.length > 0 ? (
            <div className="flex flex-col gap-2">
              {engagementEvents.slice(0, 4).map((ev) => (
                <div
                  key={ev.event_id}
                  className="flex items-center justify-between p-2.5 rounded-xl bg-[#FFF5ED] border border-[#E2D9CE] text-xs"
                >
                  <span className="font-semibold text-[#25332F] truncate">
                    {EVENT_LABELS[ev.event_type] || ev.event_type}
                    {ev.content_id ? ` · ${ev.content_id}` : ev.topic_id ? ` · ${ev.topic_id}` : ''}
                  </span>
                  <span className="font-mono text-[11px] text-[#7A8984] shrink-0 ml-2">
                    {new Date(ev.created_at).toLocaleDateString()}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#7A8984]">
              No recorded activity yet for this student.
            </p>
          )}
        </section>

        <section className="lg:col-span-4 bg-white rounded-2xl border border-[#E2D9CE] card-shadow p-6 flex flex-col gap-3">
          <div className="flex items-center gap-3">
            <TrustLearnIllustration slot="achievements" size="sm" />
            <div>
              <h2 className="text-base font-bold text-[#25332F]">Goals &amp; Insights</h2>
              <p className="text-xs text-[#7A8984]">Live mastery milestones</p>
            </div>
          </div>
          <div className="grid grid-cols-1 gap-2.5">
            <div className="p-3 rounded-xl bg-[#EDF7FF] border border-[#D6E8F8] flex flex-col gap-0.5">
              <span className="text-[11px] font-bold text-[#153F34] uppercase tracking-wide">
                Strongest Topic
              </span>
              <p className="text-xs font-semibold text-[#25332F]">
                {strongestTopic
                  ? `${strongestTopic.topic_name} (${strongestTopic.assessment_score.toFixed(1)}%)`
                  : 'No mastery records available yet.'}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-[#FAF0DC] border border-[#E9BD72]/60 flex flex-col gap-0.5">
              <span className="text-[11px] font-bold text-[#6E4B10] uppercase tracking-wide">
                Priority Goal
              </span>
              <p className="text-xs font-semibold text-[#25332F]">
                {focusTopic
                  ? `Raise ${focusTopic.topic_name} above 80% (${focusTopic.assessment_score.toFixed(1)}% now)`
                  : 'Complete your first assessment to set a goal.'}
              </p>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
};

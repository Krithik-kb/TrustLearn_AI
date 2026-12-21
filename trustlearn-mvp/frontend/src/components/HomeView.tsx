import React from 'react';
import type { NavTab } from './Sidebar';
import { StreakCard } from './StreakCard';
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

const WEEK_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'] as const;

interface CircularRingProps {
  label: string;
  value: number | null;
  color: string;
  trackColor?: string;
  sublabel: string;
}

const CircularRing: React.FC<CircularRingProps> = ({
  label,
  value,
  color,
  trackColor = '#E8EDF5',
  sublabel,
}) => {
  const radius = 34;
  const circumference = 2 * Math.PI * radius;
  const clamped = value === null ? 0 : Math.min(100, Math.max(0, value));
  const offset = circumference - (clamped / 100) * circumference;

  return (
    <div className="flex flex-col items-center text-center gap-2 p-3 rounded-2xl bg-[#F5F7FB] border border-[#E3E8F0]">
      <div className="relative w-20 h-20">
        <svg viewBox="0 0 84 84" className="w-full h-full -rotate-90" aria-hidden="true">
          <circle cx="42" cy="42" r={radius} fill="none" stroke={trackColor} strokeWidth="7" />
          <circle
            cx="42"
            cy="42"
            r={radius}
            fill="none"
            stroke={value === null ? '#CBD3E1' : color}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            className="transition-all duration-500"
          />
        </svg>
        <span className="absolute inset-0 flex items-center justify-center text-sm font-extrabold text-[#18212B] tabular-nums">
          {value === null ? '—' : `${Math.round(clamped)}%`}
        </span>
      </div>
      <div>
        <p className="text-xs font-bold text-[#18212B]">{label}</p>
        <p className="text-[11px] font-medium text-[#7B8492]">{sublabel}</p>
      </div>
    </div>
  );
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
  const fullName = masteryData?.student_name || studentName || studentId || 'Student';
  const firstName = fullName.split(' ')[0];

  const sortedByScore = [...topics].sort((a, b) => a.assessment_score - b.assessment_score);
  const focusTopic = sortedByScore[0] || null;
  const strongestTopic = sortedByScore.length > 0 ? sortedByScore[sortedByScore.length - 1] : null;

  const enrolledCount = progressItems.length;
  const completedLessons = progressItems.filter((p) => p.status === 'completed').length;
  const inProgressLessons = progressItems.filter((p) => p.status === 'in_progress');
  const activeLesson = inProgressLessons[0] || progressItems[0] || null;

  const totalMinutesSpent = progressItems.reduce(
    (sum, item) => sum + (item.time_spent_minutes || 0),
    0
  );
  const formattedTime =
    totalMinutesSpent >= 60
      ? `${(totalMinutesSpent / 60).toFixed(1)}h`
      : `${totalMinutesSpent}m`;

  const completionRate =
    enrolledCount > 0 ? Math.round((completedLessons / enrolledCount) * 100) : 0;

  const avgAssessmentScore =
    assessments.length > 0
      ? Math.round(assessments.reduce((acc, a) => acc + a.assessment_score, 0) / assessments.length)
      : null;

  const masteryRatio =
    topics.length > 0 ? Math.round((masteredCount / topics.length) * 100) : null;

  const topRecs = (rankingData?.ranked_resources || []).slice(0, 3);
  const avgTrustScore =
    topRecs.length > 0
      ? Math.round(topRecs.reduce((sum, r) => sum + r.trust_score, 0) / topRecs.length)
      : null;

  // Weekly Mon–Sun activity aggregated strictly from real engagementEvents
  const weeklyCounts = WEEK_DAYS.map((day, idx) => {
    const jsDay = (idx + 1) % 7; // Mon=1 .. Sat=6, Sun=0
    const dayEvents = engagementEvents.filter((ev) => {
      const d = new Date(ev.created_at);
      return !Number.isNaN(d.getTime()) && d.getDay() === jsDay;
    });
    const minutes = dayEvents.reduce((acc, ev) => acc + (ev.duration_seconds || 0) / 60, 0);
    return { day, count: dayEvents.length, minutes: Math.round(minutes) };
  });
  const hasWeeklyActivity = weeklyCounts.some((w) => w.count > 0);
  const maxWeeklyMetric = Math.max(1, ...weeklyCounts.map((w) => w.count));

  // Trend check preserved for existing test honesty
  const hasTrend = assessments.length >= 2;

  // Only show achievements earned from REAL backend evidence
  const earnedAchievements: Array<{ icon: string; title: string; detail: string; accent: string }> = [];
  if (completedLessons >= 1) {
    earnedAchievements.push({
      icon: 'verified',
      title: 'Verified Learner',
      detail: `${completedLessons} lesson(s) completed`,
      accent: 'bg-[#EFEDFC] text-[#5948D6]',
    });
  }
  if ((streakData?.current_streak ?? 0) >= 3) {
    earnedAchievements.push({
      icon: 'local_fire_department',
      title: 'Consistency Master',
      detail: `${streakData?.current_streak}-day active streak`,
      accent: 'bg-[#FEF9DB] text-[#6B5600]',
    });
  }
  if (masteredCount >= 1) {
    earnedAchievements.push({
      icon: 'workspace_premium',
      title: 'Topic Champion',
      detail: `${masteredCount} topic(s) at 80%+`,
      accent: 'bg-[#E6F3F4] text-[#07545B]',
    });
  }
  if (assessments.length >= 1) {
    earnedAchievements.push({
      icon: 'fact_check',
      title: 'Assessment Explorer',
      detail: `${assessments.length} quiz(es) submitted`,
      accent: 'bg-[#EFEDFC] text-[#5948D6]',
    });
  }

  return (
    <div
      className="tab-page p-4 lg:p-7 max-w-[1440px] w-full mx-auto flex flex-col gap-6"
      id="tab-home"
    >
      {/* 1. Welcome Banner (Gradient Purple -> Deep Teal) */}
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-[#5948D6] via-[#3A4DB2] to-[#07545B] text-white p-6 lg:p-8 shadow-md shadow-[#5948D6]/15">
        <div className="pointer-events-none absolute -top-20 -right-12 w-72 h-72 rounded-full bg-[#F5D94E]/15 blur-2xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 w-64 h-64 rounded-full bg-white/10 blur-2xl" />

        <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          <div className="lg:col-span-8 flex flex-col gap-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-3 py-1 rounded-full bg-white/15 border border-white/20 text-[11px] font-semibold backdrop-blur-sm">
                Adaptive Learning Active
              </span>
              <span className="px-3 py-1 rounded-full bg-[#F5D94E] text-[#18212B] text-[11px] font-bold">
                Verified Evidence Engine
              </span>
            </div>

            <div>
              <h1 className="text-2xl md:text-3xl lg:text-[34px] font-extrabold tracking-tight leading-tight">
                Welcome back, {firstName}!
              </h1>
              <p className="text-[14.5px] text-white/85 mt-1.5 max-w-2xl">
                Your learning journey is progressing beautifully. Trust what you learn.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={() => onNavigateTab('learning')}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white text-[#5948D6] text-xs font-bold hover:bg-[#EFEDFC] transition-colors cursor-pointer shadow-sm"
              >
                <span>Continue Learning</span>
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                  arrow_forward
                </span>
              </button>
              <button
                type="button"
                onClick={() => onNavigateTab('recommendations')}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white/15 border border-white/30 text-white text-xs font-bold hover:bg-white/25 transition-colors cursor-pointer"
              >
                <span className="material-symbols-outlined text-[16px] text-[#F5D94E]" aria-hidden="true">
                  route
                </span>
                <span>View Learning Plan</span>
              </button>
            </div>
          </div>

          {/* Right Educational Illustration (Graduation Cap + Books SVG) */}
          <div className="lg:col-span-4 hidden sm:flex justify-center lg:justify-end">
            <svg
              width="210"
              height="155"
              viewBox="0 0 210 155"
              fill="none"
              role="img"
              aria-label="Graduation cap and books illustration"
            >
              {/* Soft backdrop circle */}
              <circle cx="110" cy="80" r="64" fill="white" fillOpacity="0.12" />
              {/* Book stack */}
              <rect x="44" y="108" width="128" height="22" rx="6" fill="#FFFFFF" fillOpacity="0.92" />
              <rect x="52" y="114" width="60" height="4" rx="2" fill="#5948D6" fillOpacity="0.35" />
              <rect x="56" y="86" width="108" height="22" rx="6" fill="#F5D94E" />
              <rect x="66" y="92" width="52" height="4" rx="2" fill="#18212B" fillOpacity="0.22" />
              <rect x="48" y="66" width="96" height="20" rx="5" fill="#EFEDFC" />
              {/* Graduation cap */}
              <polygon points="108,18 164,42 108,66 52,42" fill="#18212B" />
              <polygon points="108,24 152,42 108,60 64,42" fill="#2A3444" />
              <path d="M78,51 V64 C78,72 138,72 138,64 V51" fill="#18212B" />
              <line x1="164" y1="42" x2="164" y2="74" stroke="#F5D94E" strokeWidth="3.5" strokeLinecap="round" />
              <circle cx="164" cy="77" r="5" fill="#F5D94E" />
              {/* Verified sparkle */}
              <circle cx="176" cy="24" r="4" fill="#F5D94E" fillOpacity="0.9" />
              <circle cx="38" cy="46" r="3" fill="#FFFFFF" fillOpacity="0.7" />
            </svg>
          </div>
        </div>
      </section>

      {/* 2. Four Statistics Cards (Real Data Only) */}
      <section aria-label="Overview Metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <article className="bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-5 flex items-center justify-between gap-3 hover:border-[#5948D6]/40 transition-colors">
          <div>
            <p className="text-xs font-semibold text-[#7B8492]">Courses Enrolled</p>
            <p className="text-[28px] font-extrabold text-[#18212B] tabular-nums leading-tight mt-1">
              {enrolledCount}
            </p>
            <p className="text-[11.5px] font-medium text-[#7B8492] mt-1">
              {completedLessons} completed · {inProgressLessons.length} active
            </p>
          </div>
          <span className="w-11 h-11 rounded-2xl bg-[#EFEDFC] text-[#5948D6] flex items-center justify-center material-symbols-outlined text-[22px] shrink-0">
            menu_book
          </span>
        </article>

        <article className="bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-5 flex items-center justify-between gap-3 hover:border-[#5948D6]/40 transition-colors">
          <div>
            <p className="text-xs font-semibold text-[#7B8492]">Learning Hours</p>
            <p className="text-[28px] font-extrabold text-[#18212B] tabular-nums leading-tight mt-1">
              {formattedTime}
            </p>
            <p className="text-[11.5px] font-medium text-[#7B8492] mt-1">
              {totalMinutesSpent > 0 ? 'Logged module study time' : 'No study time logged yet'}
            </p>
          </div>
          <span className="w-11 h-11 rounded-2xl bg-[#E6F3F4] text-[#07545B] flex items-center justify-center material-symbols-outlined text-[22px] shrink-0">
            schedule
          </span>
        </article>

        <article className="bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-5 flex items-center justify-between gap-3 hover:border-[#5948D6]/40 transition-colors">
          <div>
            <p className="text-xs font-semibold text-[#7B8492]">Completion Rate</p>
            <p className="text-[28px] font-extrabold text-[#18212B] tabular-nums leading-tight mt-1">
              {completionRate}%
            </p>
            <p className="text-[11.5px] font-medium text-[#7B8492] mt-1">
              Overall mastery: {overallScore}%
            </p>
          </div>
          <span className="w-11 h-11 rounded-2xl bg-[#FEF9DB] text-[#6B5600] flex items-center justify-center material-symbols-outlined text-[22px] shrink-0">
            task_alt
          </span>
        </article>

        <article className="bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-5 flex items-center justify-between gap-3 hover:border-[#5948D6]/40 transition-colors">
          <div>
            <p className="text-xs font-semibold text-[#7B8492]">Trust Score</p>
            <p className="text-[28px] font-extrabold text-[#18212B] tabular-nums leading-tight mt-1">
              {avgTrustScore !== null ? `${avgTrustScore}` : '—'}
            </p>
            <p className="text-[11.5px] font-medium text-[#7B8492] mt-1">
              {avgTrustScore !== null ? 'Avg across top recommendations' : 'Pending recommendations'}
            </p>
          </div>
          <span className="w-11 h-11 rounded-2xl bg-[#EFEDFC] text-[#5948D6] flex items-center justify-center material-symbols-outlined text-[22px] shrink-0">
            verified_user
          </span>
        </article>
      </section>

      {/* 3. Continue Learning + Student Learning Streak */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-5 bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-6 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-[#18212B]">Continue Learning</h2>
              <p className="text-xs text-[#7B8492]">Pick up right where you left off</p>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-[#EFEDFC] text-[#5948D6] text-[11px] font-bold">
              {activeLesson ? `${Math.round(activeLesson.progress_percent)}%` : `${overallScore}%`}
            </span>
          </div>

          <div className="p-4 rounded-2xl bg-[#F5F7FB] border border-[#E3E8F0] flex flex-col gap-3">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#5948D6]">
                {activeLesson ? activeLesson.topic_id : focusTopic ? 'Priority Topic' : 'Learning Path'}
              </p>
              <h3 className="text-sm font-bold text-[#18212B] mt-0.5">
                {activeLesson
                  ? activeLesson.content_title
                  : focusTopic
                    ? focusTopic.topic_name
                    : 'Start your first module'}
              </h3>
              <p className="text-xs text-[#7B8492] mt-0.5">
                {activeLesson
                  ? `${Math.max(0, 100 - Math.round(activeLesson.progress_percent))}% remaining to complete`
                  : `${completedLessons} lesson(s) completed · ${assessments.length} assessment(s) logged`}
              </p>
            </div>

            <div className="w-full h-2 rounded-full bg-white border border-[#E3E8F0] overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#5948D6] to-[#07545B] transition-all duration-300"
                style={{
                  width: `${Math.min(
                    100,
                    Math.max(
                      0,
                      activeLesson
                        ? activeLesson.progress_percent
                        : focusTopic
                          ? focusTopic.assessment_score
                          : overallScore
                    )
                  )}%`,
                }}
              />
            </div>
          </div>

          <button
            type="button"
            onClick={() => onNavigateTab('learning')}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#5948D6] text-white text-xs font-bold hover:bg-[#4938C0] transition-colors cursor-pointer"
          >
            <span>Resume Lesson</span>
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              play_arrow
            </span>
          </button>
        </section>

        <div className="lg:col-span-7">
          <StreakCard
            streakData={streakData}
            loading={streakLoading}
            error={streakError}
            onRetry={onRetryStreak}
          />
        </div>
      </div>

      {/* 4. Learning Progress Rings + Weekly Activity Bar Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-6 bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#18212B]">Learning Progress</h2>
              <p className="text-xs text-[#7B8492]">Real mastery &amp; verification indicators</p>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('performance')}
              className="text-xs font-bold text-[#5948D6] hover:underline cursor-pointer"
            >
              Details
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <CircularRing
              label="Overall"
              value={topics.length > 0 ? overallScore : null}
              color="#5948D6"
              sublabel={topics.length > 0 ? 'Avg mastery' : 'No data yet'}
            />
            <CircularRing
              label="Mastered"
              value={masteryRatio}
              color="#07545B"
              sublabel={`${masteredCount}/${topics.length || 0} topics`}
            />
            <CircularRing
              label="Assessments"
              value={avgAssessmentScore}
              color="#F5D94E"
              trackColor="#F1F4F9"
              sublabel={`${assessments.length} logged`}
            />
            <CircularRing
              label="Trust Score"
              value={avgTrustScore}
              color="#5948D6"
              sublabel={avgTrustScore !== null ? 'Top recs' : 'Unavailable'}
            />
          </div>

          {!hasTrend && (
            <div className="rounded-xl bg-[#F5F7FB] border border-dashed border-[#CBD3E1] px-4 py-3 text-xs text-[#7B8492] flex items-center gap-2">
              <span className="material-symbols-outlined text-[18px] text-[#7B8492]" aria-hidden="true">
                info
              </span>
              <span>
                <strong className="text-[#18212B]">Historical trend unavailable</strong> — complete at
                least 2 assessments to plot progression.
              </span>
            </div>
          )}
        </section>

        <section className="lg:col-span-6 bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#18212B]">Weekly Learning Activity</h2>
              <p className="text-xs text-[#7B8492]">Monday to Sunday recorded events</p>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-[#E6F3F4] text-[#07545B] text-[11px] font-bold">
              {engagementEvents.length} events
            </span>
          </div>

          {hasWeeklyActivity ? (
            <div className="flex items-end justify-between gap-2.5 h-40 pt-4 px-2">
              {weeklyCounts.map((w) => {
                const heightPct = Math.max(w.count > 0 ? 18 : 6, Math.round((w.count / maxWeeklyMetric) * 100));
                return (
                  <div
                    key={w.day}
                    className="flex-1 flex flex-col items-center gap-2 h-full justify-end"
                    title={`${w.day}: ${w.count} activity event(s)${w.minutes > 0 ? ` · ${w.minutes}m` : ''}`}
                  >
                    <span className="text-[10.5px] font-bold text-[#5948D6] tabular-nums">
                      {w.count > 0 ? w.count : ''}
                    </span>
                    <div className="w-full max-w-[34px] h-[108px] rounded-lg bg-[#F1F4F9] flex items-end overflow-hidden">
                      <div
                        className={`w-full rounded-lg transition-all duration-300 ${
                          w.count > 0 ? 'bg-gradient-to-t from-[#5948D6] to-[#7D6FE6]' : 'bg-[#DCE3EE]'
                        }`}
                        style={{ height: `${heightPct}%` }}
                      />
                    </div>
                    <span className="text-[11px] font-semibold text-[#7B8492]">{w.day}</span>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="h-40 rounded-2xl bg-[#F5F7FB] border border-dashed border-[#CBD3E1] flex flex-col items-center justify-center text-center p-4 gap-1.5">
              <span className="material-symbols-outlined text-[28px] text-[#7B8492]" aria-hidden="true">
                bar_chart
              </span>
              <p className="text-xs font-bold text-[#18212B]">No weekly activity recorded yet</p>
              <p className="text-[11.5px] text-[#7B8492] max-w-xs">
                Start a lesson, verify content, or submit a quiz to populate your daily chart.
              </p>
            </div>
          )}
        </section>
      </div>

      {/* 5. Recommended For You, Recent Activity, Achievements & Learning Goals */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-5 bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-6 flex flex-col gap-3.5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#18212B]">Recommended For You</h2>
              <p className="text-xs text-[#7B8492]">Live personalized &amp; TrustScore verified</p>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('recommendations')}
              className="text-xs font-bold text-[#5948D6] hover:underline cursor-pointer shrink-0"
            >
              See all
            </button>
          </div>
          {topRecs.length > 0 ? (
            <div className="flex flex-col gap-2.5">
              {topRecs.map((rec) => (
                <button
                  key={rec.content_id}
                  type="button"
                  onClick={() => onNavigateTab('recommendations')}
                  className="text-left p-3.5 rounded-2xl bg-[#F5F7FB] border border-[#E3E8F0] hover:border-[#5948D6]/40 hover:bg-[#EFEDFC]/50 transition-all flex items-center justify-between gap-3 cursor-pointer"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-[#18212B] truncate">{rec.title}</p>
                    <p className="text-[11px] text-[#7B8492] mt-0.5 truncate">
                      {rec.topic_name} · {rec.content_type} · Match {Math.round(rec.personalization_score * 100)}%
                    </p>
                  </div>
                  <span className="px-2.5 py-1 rounded-full bg-white text-[#07545B] border border-[#CBE4E6] font-mono text-[11px] font-bold shrink-0">
                    Trust {rec.trust_score.toFixed(0)}
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#7B8492]">
              No recommendations loaded yet for this student.
            </p>
          )}
        </section>

        <section className="lg:col-span-4 bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-6 flex flex-col gap-3.5">
          <h2 className="text-base font-bold text-[#18212B]">Recent Learning Activity</h2>
          {engagementEvents.length > 0 ? (
            <div className="flex flex-col gap-2.5">
              {engagementEvents.slice(0, 4).map((ev) => (
                <div
                  key={ev.event_id}
                  className="flex items-start gap-3 p-2.5 rounded-xl bg-[#F5F7FB] border border-[#E3E8F0]"
                >
                  <span className="w-2.5 h-2.5 mt-1.5 rounded-full bg-[#5948D6] shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-semibold text-[#18212B] truncate">
                      {EVENT_LABELS[ev.event_type] || ev.event_type}
                      {ev.content_id ? ` · ${ev.content_id}` : ev.topic_id ? ` · ${ev.topic_id}` : ''}
                    </p>
                    <p className="text-[11px] font-mono text-[#7B8492]">
                      {new Date(ev.created_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#7B8492]">No recorded activity yet for this student.</p>
          )}
        </section>

        <div className="lg:col-span-3 flex flex-col gap-6">
          {/* Latest Achievements (Earned Only) */}
          <section className="bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-5 flex flex-col gap-3">
            <h2 className="text-base font-bold text-[#18212B]">Latest Achievements</h2>
            {earnedAchievements.length > 0 ? (
              <div className="flex flex-col gap-2">
                {earnedAchievements.slice(0, 3).map((ach) => (
                  <div
                    key={ach.title}
                    className="flex items-center gap-2.5 p-2.5 rounded-xl bg-[#F5F7FB] border border-[#E3E8F0]"
                  >
                    <span
                      className={`w-8 h-8 rounded-lg flex items-center justify-center material-symbols-outlined text-[18px] shrink-0 ${ach.accent}`}
                    >
                      {ach.icon}
                    </span>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-[#18212B] truncate">{ach.title}</p>
                      <p className="text-[10.5px] text-[#7B8492] truncate">{ach.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#7B8492]">
                Complete lessons or quizzes to unlock verified achievements.
              </p>
            )}
          </section>

          {/* Learning Goals */}
          <section className="bg-white rounded-2xl border border-[#E3E8F0] card-shadow p-5 flex flex-col gap-2.5">
            <h2 className="text-base font-bold text-[#18212B]">Learning Goals</h2>
            <div className="p-3 rounded-xl bg-[#EFEDFC] border border-[#DDD8FA]">
              <p className="text-[10.5px] font-bold uppercase tracking-wide text-[#5948D6]">
                Priority Goal
              </p>
              <p className="text-xs font-semibold text-[#18212B] mt-0.5">
                {focusTopic
                  ? `Raise ${focusTopic.topic_name} above 80% (${focusTopic.assessment_score.toFixed(1)}% now)`
                  : 'Complete your first assessment to set a goal.'}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-[#E6F3F4] border border-[#CBE4E6]">
              <p className="text-[10.5px] font-bold uppercase tracking-wide text-[#07545B]">
                Strongest Topic
              </p>
              <p className="text-xs font-semibold text-[#18212B] mt-0.5">
                {strongestTopic
                  ? `${strongestTopic.topic_name} (${strongestTopic.assessment_score.toFixed(1)}%)`
                  : 'No mastery records available yet.'}
              </p>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};

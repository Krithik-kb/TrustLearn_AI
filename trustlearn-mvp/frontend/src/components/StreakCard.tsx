import React from 'react';
import type { StudentStreakResponseV1 } from '../types/api';

interface StreakCardProps {
  streakData: StudentStreakResponseV1 | null;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
}

export const StreakCard: React.FC<StreakCardProps> = ({
  streakData,
  loading = false,
  error = null,
  onRetry,
}) => {
  if (loading && !streakData) {
    return (
      <section
        aria-label="Learning Streak"
        className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] p-5 flex items-center justify-between gap-4"
      >
        <div className="space-y-2 flex-1">
          <div className="h-4 w-36 rounded bg-white/80 animate-pulse" />
          <div className="h-7 w-24 rounded bg-white/80 animate-pulse" />
          <div className="h-3 w-56 rounded bg-white/80 animate-pulse" />
        </div>
      </section>
    );
  }

  if (error && !streakData) {
    return (
      <section
        aria-label="Learning Streak"
        className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] p-5 flex flex-wrap items-center justify-between gap-4"
      >
        <div>
          <h2 className="text-sm font-bold text-[#25332F]">Learning Streak</h2>
          <p className="text-xs text-[#7A8984] mt-0.5">{error}</p>
        </div>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="px-3 py-1.5 rounded-lg bg-[#153F34] text-white text-xs font-semibold hover:bg-[#1E5647] transition-colors cursor-pointer"
          >
            Retry
          </button>
        )}
      </section>
    );
  }

  const currentStreak = streakData?.current_streak ?? 0;
  const longestStreak = streakData?.longest_streak ?? 0;
  const completedToday = streakData?.completed_today ?? false;
  const last7Days = streakData?.last_7_days ?? [];
  const activeLast7 = streakData?.active_days_last_7 ?? 0;
  const motivational =
    streakData?.motivational_message ||
    'Start your learning streak today — complete a lesson or quiz to light the flame!';
  const isLit = currentStreak > 0;

  return (
    <section
      aria-label="Student Learning Streak"
      data-testid="learning-streak-card"
      className="bg-[#EDF7FF] rounded-2xl border border-[#D6E8F8] card-shadow p-5 grid grid-cols-1 lg:grid-cols-12 gap-5 items-center"
    >
      {/* Left: 3D Animated Burning Flame + Current/Longest Streak */}
      <div className="lg:col-span-5 flex items-center gap-4">
        <div
          data-3d-slot="streak-flame"
          data-asset-type="2d-placeholder-glb-ready"
          className="w-20 h-20 rounded-2xl bg-white border border-[#D6E8F8] flex items-center justify-center shrink-0 shadow-sm relative overflow-hidden"
        >
          <svg
            viewBox="0 0 100 100"
            className="w-16 h-16"
            role="img"
            aria-label={isLit ? 'Animated burning learning streak flame' : 'Idle streak flame'}
          >
            <defs>
              <radialGradient id="flameGlow" cx="50%" cy="62%" r="46%">
                <stop offset="0%" stopColor={isLit ? '#E9BD72' : '#CBD5E1'} stopOpacity="0.45" />
                <stop offset="100%" stopColor="#EDF7FF" stopOpacity="0" />
              </radialGradient>
              <linearGradient id="flameOuterGrad" x1="50%" y1="0%" x2="50%" y2="100%">
                <stop offset="0%" stopColor={isLit ? '#F59E0B' : '#94A3B8'} />
                <stop offset="55%" stopColor={isLit ? '#D97706' : '#7A8984'} />
                <stop offset="100%" stopColor={isLit ? '#153F34' : '#64748B'} />
              </linearGradient>
              <linearGradient id="flameMidGrad" x1="50%" y1="0%" x2="50%" y2="100%">
                <stop offset="0%" stopColor={isLit ? '#FDE68A' : '#E2E8F0'} />
                <stop offset="100%" stopColor={isLit ? '#E9BD72' : '#94A3B8'} />
              </linearGradient>
              <radialGradient id="flameCoreGrad" cx="50%" cy="65%" r="55%">
                <stop offset="0%" stopColor="#FFFFFF" />
                <stop offset="100%" stopColor={isLit ? '#FEF3C7' : '#F1F5F9'} />
              </radialGradient>
            </defs>

            {/* Ambient 3D base shadow & glow */}
            <ellipse cx="50" cy="86" rx="22" ry="5" fill="#153F34" fillOpacity="0.14" />
            <circle cx="50" cy="56" r="40" fill="url(#flameGlow)" />

            {/* Outer 3D flame tongue */}
            <path
              className={isLit ? 'streak-flame-outer' : ''}
              d="M50 14 C61 29, 76 42, 74 62 C73 75, 63 85, 50 85 C37 85, 27 75, 26 62 C24 44, 38 35, 42 25 C44 31, 47 33, 50 14 Z"
              fill="url(#flameOuterGrad)"
            />

            {/* Mid golden-amber flame */}
            <path
              className={isLit ? 'streak-flame-inner' : ''}
              d="M50 30 C58 41, 66 50, 65 64 C64 74, 58 81, 50 81 C42 81, 36 74, 35 64 C34 52, 43 44, 50 30 Z"
              fill="url(#flameMidGrad)"
            />

            {/* Hot inner 3D core */}
            <path
              className={isLit ? 'streak-flame-inner' : ''}
              d="M50 48 C55 55, 59 61, 58 69 C57 75, 54 79, 50 79 C46 79, 43 75, 42 69 C41 61, 45 55, 50 48 Z"
              fill="url(#flameCoreGrad)"
            />

            {/* Rising embers when streak is active */}
            {isLit && (
              <>
                <circle className="streak-flame-ember-1" cx="42" cy="30" r="2.2" fill="#E9BD72" />
                <circle className="streak-flame-ember-2" cx="60" cy="34" r="1.8" fill="#F59E0B" />
              </>
            )}
          </svg>
        </div>

        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#153F34]">
              Learning Streak
            </span>
            <span
              className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                completedToday
                  ? 'bg-[#153F34] text-white border-[#153F34]'
                  : 'bg-[#FAF0DC] text-[#6E4B10] border-[#E9BD72]/70'
              }`}
            >
              {completedToday ? 'Completed Today' : 'Pending Today'}
            </span>
          </div>

          <div className="flex items-baseline gap-3">
            <p className="text-2xl sm:text-3xl font-extrabold text-[#25332F] tabular-nums">
              {currentStreak} {currentStreak === 1 ? 'Day' : 'Days'}
            </p>
            <span className="text-xs font-semibold text-[#52625D] tabular-nums">
              Longest: <strong className="text-[#153F34]">{longestStreak}d</strong>
            </span>
          </div>

          <p className="text-xs text-[#52625D] leading-snug">{motivational}</p>
        </div>
      </div>

      {/* Right: 7-Day Activity Indicator */}
      <div className="lg:col-span-7 bg-white rounded-xl border border-[#D6E8F8] p-4 flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-bold text-[#25332F]">Last 7 Days Activity</span>
          <span className="font-mono text-[11px] font-semibold text-[#153F34] bg-[#EDF7FF] px-2.5 py-0.5 rounded-full border border-[#D6E8F8] tabular-nums">
            {activeLast7} / 7 active days
          </span>
        </div>

        <div className="grid grid-cols-7 gap-2">
          {last7Days.map((day) => (
            <div
              key={day.date}
              title={`${day.date} — ${day.active ? 'Qualified activity' : 'No qualifying activity'}`}
              className={`rounded-xl py-2 px-1 flex flex-col items-center justify-center gap-1 border transition-colors ${
                day.active
                  ? 'bg-[#153F34] text-white border-[#153F34]'
                  : day.is_today
                    ? 'bg-[#FFF5ED] text-[#25332F] border-[#E9BD72]'
                    : 'bg-[#FFF5ED]/60 text-[#7A8984] border-[#E2D9CE]'
              }`}
            >
              <span className="text-[10px] font-bold uppercase tracking-wide">
                {day.day_label}
              </span>
              <span
                className={`w-6 h-6 rounded-full flex items-center justify-center text-[13px] ${
                  day.active
                    ? 'bg-[#E9BD72] text-[#153F34]'
                    : 'bg-white border border-[#E2D9CE] text-[#7A8984]'
                }`}
                aria-hidden="true"
              >
                <span className="material-symbols-outlined text-[14px]">
                  {day.active ? 'local_fire_department' : day.is_today ? 'schedule' : 'remove'}
                </span>
              </span>
              <span className="text-[9px] font-semibold">
                {day.is_today ? 'Today' : day.date.slice(8)}
              </span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

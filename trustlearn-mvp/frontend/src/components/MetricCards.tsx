import React from 'react';

interface MetricCardsProps {
  overallScore: number;
  masteredCount: number;
  totalTopics: number;
  weaknessCount: number;
  averageQuizScore: number | null;
}

export const MetricCards: React.FC<MetricCardsProps> = ({
  overallScore,
  masteredCount,
  totalTopics,
  weaknessCount,
  averageQuizScore,
}) => {
  const masteredPercent = totalTopics > 0 ? Math.round((masteredCount / totalTopics) * 100) : 0;
  const weaknessPercent = totalTopics > 0 ? Math.min(100, Math.round((weaknessCount / totalTopics) * 100)) : 0;

  return (
    <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5" data-purpose="summary-stats-grid">
      {/* Metric 1: Overall Performance */}
      <div className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between hover:border-emerald-200 transition-all">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path
                d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          <span className="text-xs font-semibold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full flex items-center gap-0.5">
            ↑ 8%
          </span>
        </div>
        <div className="mt-4">
          <p className="text-xs font-semibold text-slate-400">Overall Performance</p>
          <div className="text-2xl font-extrabold text-slate-800 tracking-tight mt-1">{overallScore}%</div>
          <p className="text-[11px] text-slate-400 mt-0.5">compared to last month</p>
        </div>
        <div className="mt-4 h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
          <div className="h-full bg-emerald-500 rounded-full transition-all duration-700" style={{ width: `${overallScore}%` }} />
        </div>
      </div>

      {/* Metric 2: Topics Mastered */}
      <div className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between hover:border-blue-200 transition-all">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </div>
          <span className="text-xs font-medium text-slate-400">Target: {totalTopics || 15}</span>
        </div>
        <div className="mt-4">
          <p className="text-xs font-semibold text-slate-400">Topics Mastered</p>
          <div className="text-2xl font-extrabold text-slate-800 tracking-tight mt-1">
            {masteredCount} / {totalTopics || 15}
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5">{masteredPercent}% completed</p>
        </div>
        <div className="mt-4 h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
          <div className="h-full bg-blue-600 rounded-full transition-all duration-700" style={{ width: `${masteredPercent}%` }} />
        </div>
      </div>

      {/* Metric 3: Areas Needing Focus */}
      <div className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between hover:border-purple-200 transition-all">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <circle cx="12" cy="12" r="10" strokeWidth="2" />
              <circle cx="12" cy="12" r="6" strokeWidth="2" />
              <circle cx="12" cy="12" r="2" strokeWidth="2" />
            </svg>
          </div>
          <span className="text-xs font-semibold text-purple-600 bg-purple-50 px-2 py-0.5 rounded-full">
            High Priority
          </span>
        </div>
        <div className="mt-4">
          <p className="text-xs font-semibold text-slate-400">Areas Needing Focus</p>
          <div className="text-2xl font-extrabold text-slate-800 tracking-tight mt-1">{weaknessCount}</div>
          <p className="text-[11px] text-slate-400 mt-0.5">topics to improve</p>
        </div>
        <div className="mt-4 h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
          <div className="h-full bg-purple-600 rounded-full transition-all duration-700" style={{ width: `${weaknessPercent || 45}%` }} />
        </div>
      </div>

      {/* Metric 4: Average Quiz Score */}
      <div className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between hover:border-amber-200 transition-all">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-amber-50 text-amber-500 flex items-center justify-center">
            <svg className="w-5 h-5 fill-current" viewBox="0 0 24 24">
              <path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z" />
            </svg>
          </div>
          {averageQuizScore !== null ? (
            <span className="text-xs font-semibold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full flex items-center gap-0.5">
              ↑ 12%
            </span>
          ) : (
            <span className="text-xs font-medium text-slate-400 bg-slate-100 px-2 py-0.5 rounded-full">
              Baseline
            </span>
          )}
        </div>
        <div className="mt-4">
          <p className="text-xs font-semibold text-slate-400">Average Quiz Score</p>
          <div className="text-2xl font-extrabold text-slate-800 tracking-tight mt-1">
            {averageQuizScore !== null ? `${averageQuizScore}%` : 'Unavailable'}
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5">
            {averageQuizScore !== null ? 'compared to last month' : 'No quiz records submitted'}
          </p>
        </div>
        <div className="mt-4 h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
          <div
            className="h-full bg-amber-500 rounded-full transition-all duration-700"
            style={{ width: `${averageQuizScore ?? 0}%` }}
          />
        </div>
      </div>
    </section>
  );
};

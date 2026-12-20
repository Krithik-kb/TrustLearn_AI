import React from 'react';
import type { EngagementEventItemV1 } from '../types/api';

interface RecentActivityCardProps {
  onViewAll?: () => void;
  events?: EngagementEventItemV1[];
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
}

const EVENT_LABELS: Record<string, string> = {
  content_viewed: 'Viewed content',
  content_started: 'Started lesson',
  content_completed: 'Completed lesson',
  bookmark_added: 'Bookmarked resource',
  quiz_attempted: 'Attempted quiz',
  recommendation_clicked: 'Opened recommendation',
};

function formatEventTimestamp(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export const RecentActivityCard: React.FC<RecentActivityCardProps> = ({
  onViewAll,
  events = [],
  loading = false,
  error = null,
  onRetry,
}) => {
  return (
    <div
      className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between"
      data-purpose="recent-activity-card"
    >
      <div className="flex items-center justify-between mb-2">
        <h2 className="text-sm font-bold text-slate-800">Recent Activity</h2>
        {onViewAll && (
          <button
            type="button"
            onClick={onViewAll}
            className="text-xs font-semibold text-blue-600 hover:text-blue-700 transition-colors cursor-pointer"
          >
            View All →
          </button>
        )}
      </div>

      {loading ? (
        <div className="py-6 text-center text-xs text-slate-500">Loading activity...</div>
      ) : error ? (
        <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 space-y-2">
          <p>{error}</p>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="px-2.5 py-1 bg-rose-600 text-white rounded-lg font-semibold hover:bg-rose-700 cursor-pointer"
            >
              Retry
            </button>
          )}
        </div>
      ) : events.length === 0 ? (
        <div className="py-6 text-center text-xs text-slate-400">
          No recorded activity yet for this student.
        </div>
      ) : (
        <div className="space-y-3 pt-1 text-xs">
          {events.slice(0, 5).map((ev) => {
            const label = EVENT_LABELS[ev.event_type] || ev.event_type;
            const isCompleted = ev.event_type === 'content_completed';
            const isStarted = ev.event_type === 'content_started';
            const isRec = ev.event_type === 'recommendation_clicked';

            const iconClass = isCompleted
              ? 'w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 bg-emerald-100 text-emerald-600'
              : isStarted
                ? 'w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 bg-blue-100 text-blue-600'
                : isRec
                  ? 'w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 bg-purple-100 text-purple-600'
                  : 'w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5 bg-indigo-100 text-indigo-600';

            return (
              <div key={ev.event_id} className="flex items-start gap-2.5">
                <div className={iconClass}>
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                    {isCompleted ? (
                      <path d="M5 13l4 4L19 7" strokeLinecap="round" strokeLinejoin="round" />
                    ) : (
                      <path d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" strokeLinecap="round" strokeLinejoin="round" />
                    )}
                  </svg>
                </div>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-slate-700 truncate">
                    {label}
                    {ev.content_id ? `: ${ev.content_id}` : ''}
                  </p>
                  <p className="text-[11px] text-slate-400">{formatEventTimestamp(ev.created_at)}</p>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

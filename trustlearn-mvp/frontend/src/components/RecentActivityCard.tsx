import React from 'react';

interface ActivityItem {
  id: string;
  type: 'completed' | 'watched' | 'attempted' | 'read' | 'viewed';
  title: string;
  timestamp: string;
}

interface RecentActivityCardProps {
  onViewAll?: () => void;
  activities?: ActivityItem[];
}

export const RecentActivityCard: React.FC<RecentActivityCardProps> = ({
  onViewAll,
  activities = [
    { id: '1', type: 'completed', title: 'Completed: Arrays & Strings Quiz', timestamp: '2 hours ago' },
    { id: '2', type: 'watched', title: 'Watched: Binary Search (Video)', timestamp: '4 hours ago' },
    { id: '3', type: 'attempted', title: 'Attempted: Graphs Practice Set', timestamp: '6 hours ago' },
    { id: '4', type: 'read', title: 'Read: Dynamic Programming Notes', timestamp: '1 day ago' },
    { id: '5', type: 'viewed', title: 'Viewed Recommendation', timestamp: '1 day ago' },
  ],
}) => {
  return (
    <div
      className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between"
      data-purpose="recent-activity-card"
    >
      <div className="flex items-center justify-between mb-2">
        <h2 className="text-sm font-bold text-slate-800">Recent Activity</h2>
        <button onClick={onViewAll} className="text-xs font-semibold text-blue-600 hover:text-blue-700 transition-colors">
          View All →
        </button>
      </div>

      <div className="space-y-3.5 pt-1 text-xs">
        {activities.map((act) => {
          let icon = null;
          let iconClass = 'w-6 h-6 rounded-full flex items-center justify-center shrink-0 mt-0.5';

          if (act.type === 'completed') {
            iconClass += ' bg-emerald-100 text-emerald-600';
            icon = (
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <path d="M5 13l4 4L19 7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            );
          } else if (act.type === 'watched') {
            iconClass += ' bg-purple-100 text-purple-600';
            icon = (
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <polygon points="5 3 19 12 5 21 5 3" />
              </svg>
            );
          } else if (act.type === 'attempted') {
            iconClass += ' bg-amber-100 text-amber-600';
            icon = (
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <path d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            );
          } else if (act.type === 'read') {
            iconClass += ' bg-blue-100 text-blue-600';
            icon = (
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <path
                  d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            );
          } else {
            iconClass += ' bg-indigo-100 text-indigo-600';
            icon = (
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" strokeLinecap="round" strokeLinejoin="round" />
                <path
                  d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            );
          }

          return (
            <div key={act.id} className="flex items-start gap-3">
              <span className={iconClass}>{icon}</span>
              <div>
                <p className="font-bold text-slate-700 leading-snug">{act.title}</p>
                <span className="text-[10px] text-slate-400 font-medium">{act.timestamp}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

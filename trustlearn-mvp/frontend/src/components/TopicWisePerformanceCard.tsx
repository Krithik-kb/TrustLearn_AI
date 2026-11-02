import React from 'react';
import type { TopicMasteryItem } from '../types/api';

interface TopicWisePerformanceCardProps {
  topicMastery?: TopicMasteryItem[];
  onViewAll?: () => void;
}

export const TopicWisePerformanceCard: React.FC<TopicWisePerformanceCardProps> = ({
  topicMastery,
  onViewAll,
}) => {
  // If backend topics exist, use them. Otherwise default to Stitch reference topics.
  const displayTopics =
    topicMastery && topicMastery.length > 0
      ? topicMastery.map((tm) => {
          const score = Math.round(tm.assessment_score);
          const trend = score >= 75 ? '↑' : score >= 60 ? '—' : '↓';
          const trendColor = score >= 75 ? 'text-emerald-600' : score >= 60 ? 'text-slate-400' : 'text-rose-500';
          const dotColor =
            score >= 80
              ? 'bg-emerald-500'
              : score >= 70
              ? 'bg-blue-500'
              : score >= 60
              ? 'bg-purple-500'
              : score >= 50
              ? 'bg-amber-500'
              : 'bg-rose-500';

          return {
            name: tm.topic_name,
            score: `${score}%`,
            trend,
            trendColor,
            dotColor,
          };
        })
      : [
          { name: 'Arrays & Strings', score: '85%', trend: '↑', trendColor: 'text-emerald-600', dotColor: 'bg-emerald-500' },
          { name: 'Linked Lists', score: '70%', trend: '↑', trendColor: 'text-emerald-600', dotColor: 'bg-blue-500' },
          { name: 'Trees', score: '65%', trend: '—', trendColor: 'text-slate-400', dotColor: 'bg-purple-500' },
          { name: 'Graphs', score: '58%', trend: '↓', trendColor: 'text-rose-500', dotColor: 'bg-rose-500' },
          { name: 'Dynamic Programming', score: '45%', trend: '↓', trendColor: 'text-rose-500', dotColor: 'bg-amber-500' },
          { name: 'Databases', score: '80%', trend: '↑', trendColor: 'text-emerald-600', dotColor: 'bg-teal-500' },
        ];

  return (
    <div
      className="bg-white rounded-2xl p-5 border border-[#e8edf5] card-shadow flex flex-col justify-between"
      data-purpose="topic-performance-table"
    >
      <div className="flex items-center justify-between mb-2">
        <h2 className="text-sm font-bold text-slate-800">Topic-wise Performance</h2>
        <button onClick={onViewAll} className="text-xs font-semibold text-blue-600 hover:text-blue-700 transition-colors">
          View All →
        </button>
      </div>

      <div className="divide-y divide-slate-100 text-xs">
        {/* Header row */}
        <div className="grid grid-cols-12 py-1.5 text-[10px] text-slate-400 font-semibold uppercase">
          <div className="col-span-6">Topic</div>
          <div className="col-span-4 text-right">Performance</div>
          <div className="col-span-2 text-right">Trend</div>
        </div>

        {/* Topic Rows */}
        {displayTopics.slice(0, 6).map((item, idx) => (
          <div key={idx} className="grid grid-cols-12 py-2 items-center">
            <div className="col-span-6 flex items-center gap-1.5 font-medium text-slate-700 truncate">
              <span className={`w-2 h-2 rounded-full ${item.dotColor} shrink-0`} />
              <span className="truncate">{item.name}</span>
            </div>
            <div className="col-span-4 text-right font-bold text-slate-800">{item.score}</div>
            <div className={`col-span-2 text-right font-bold ${item.trendColor}`}>{item.trend}</div>
          </div>
        ))}
      </div>
    </div>
  );
};

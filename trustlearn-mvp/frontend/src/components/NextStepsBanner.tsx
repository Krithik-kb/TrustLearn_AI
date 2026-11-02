import React from 'react';

interface NextStepsBannerProps {
  weakTopics?: string[];
  remainingTopics?: number;
  onViewRecommendations?: () => void;
}

export const NextStepsBanner: React.FC<NextStepsBannerProps> = ({
  weakTopics = ['Graph Algorithms', 'Dynamic Programming'],
  remainingTopics = 3,
  onViewRecommendations,
}) => {
  const topic1 = weakTopics[0] || 'Graph Algorithms';
  const topic2 = weakTopics[1] || 'Dynamic Programming';

  return (
    <section
      className="bg-gradient-to-r from-[#eef2ff] via-[#f5f3ff] to-[#eff6ff] rounded-2xl p-5 border border-indigo-100 card-shadow flex flex-col md:flex-row items-center justify-between gap-4"
      data-purpose="next-steps-banner"
    >
      <div className="flex items-center gap-3.5">
        <div className="w-10 h-10 rounded-xl bg-purple-600 text-white flex items-center justify-center shrink-0 shadow-md shadow-purple-500/20">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2.2" viewBox="0 0 24 24">
            <circle cx="12" cy="12" r="10" />
            <circle cx="12" cy="12" r="6" />
            <circle cx="12" cy="12" r="2" />
          </svg>
        </div>
        <div>
          <h4 className="text-sm font-bold text-slate-800">Your Next Steps</h4>
          <p className="text-xs text-slate-500">Based on your performance, here are your suggested focus areas:</p>

          {/* Focus Action Pill Tags */}
          <div className="flex flex-wrap gap-2 mt-2">
            <button
              onClick={onViewRecommendations}
              className="text-xs font-semibold px-3 py-1 bg-white hover:bg-slate-50 border border-slate-200 text-slate-700 rounded-full shadow-sm transition-colors"
            >
              Practice {topic1}
            </button>
            <button
              onClick={onViewRecommendations}
              className="text-xs font-semibold px-3 py-1 bg-white hover:bg-slate-50 border border-slate-200 text-slate-700 rounded-full shadow-sm transition-colors"
            >
              Review {topic2}
            </button>
            <span className="text-xs font-semibold px-3 py-1 bg-emerald-100/70 border border-emerald-200 text-emerald-800 rounded-full">
              Complete {remainingTopics} more topics to reach your goal
            </span>
          </div>
        </div>
      </div>

      {/* Call to action button */}
      <button
        onClick={onViewRecommendations}
        className="shrink-0 px-5 py-2.5 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white text-xs font-bold rounded-xl shadow-md shadow-blue-500/20 flex items-center gap-1.5 transition-all cursor-pointer"
      >
        <span>View Recommendations</span>
        <span>→</span>
      </button>
    </section>
  );
};

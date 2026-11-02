import React from 'react';

interface SubjectItem {
  name: string;
  score: number;
  color: 'blue' | 'emerald' | 'purple' | 'amber';
}

interface SubjectWisePerformanceProps {
  onViewDetails?: () => void;
  subjects?: SubjectItem[];
}

export const SubjectWisePerformance: React.FC<SubjectWisePerformanceProps> = ({
  onViewDetails,
  subjects = [
    { name: 'Mathematics', score: 85, color: 'blue' },
    { name: 'Computer Science', score: 72, color: 'emerald' },
    { name: 'Physics', score: 60, color: 'purple' },
    { name: 'English', score: 45, color: 'amber' },
  ],
}) => {
  return (
    <div
      className="lg:col-span-4 bg-white rounded-2xl p-6 border border-[#e8edf5] card-shadow flex flex-col justify-between"
      data-purpose="subject-wise-card"
    >
      <div className="flex items-center justify-between pb-3 border-b border-slate-100">
        <h2 className="text-base font-bold text-slate-800">Subject-wise Performance</h2>
        <button
          onClick={onViewDetails}
          className="text-xs font-semibold text-blue-600 hover:text-blue-700 flex items-center gap-1 transition-colors"
        >
          View Details <span className="text-sm">→</span>
        </button>
      </div>

      <div className="space-y-4 pt-2">
        {subjects.map((sub) => {
          let iconBg = 'bg-blue-100 text-blue-600';
          let barBg = 'bg-blue-600';

          if (sub.color === 'emerald') {
            iconBg = 'bg-emerald-100 text-emerald-600';
            barBg = 'bg-emerald-500';
          } else if (sub.color === 'purple') {
            iconBg = 'bg-purple-100 text-purple-600';
            barBg = 'bg-purple-600';
          } else if (sub.color === 'amber') {
            iconBg = 'bg-amber-100 text-amber-600';
            barBg = 'bg-amber-500';
          }

          return (
            <div key={sub.name} className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <span className={`w-7 h-7 rounded-lg ${iconBg} flex items-center justify-center shrink-0`}>
                    {sub.name === 'Mathematics' ? (
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                        <path
                          d="M9 7h6m0 10v-3m-3 3h.01M9 17h.01M9 14h.01M12 14h.01M15 11h.01M12 11h.01M9 11h.01M7 21h10a2 2 0 002-2V5a2 2 0 00-2-2H7a2 2 0 00-2 2v14a2 2 0 002 2z"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    ) : sub.name === 'Computer Science' ? (
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                        <path
                          d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    ) : sub.name === 'Physics' ? (
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                        <path
                          d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    ) : (
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                        <path
                          d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    )}
                  </span>
                  <span className="font-bold text-slate-700">{sub.name}</span>
                </div>
                <span className="font-bold text-slate-800">{sub.score}%</span>
              </div>
              <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full ${barBg} rounded-full transition-all duration-700`}
                  style={{ width: `${sub.score}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

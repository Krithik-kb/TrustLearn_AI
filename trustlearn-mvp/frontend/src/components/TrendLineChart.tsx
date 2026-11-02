import React, { useState } from 'react';

interface TrendLineChartProps {
  currentScore: number;
  weakTopics?: string[];
  masteredCount?: number;
}

export const TrendLineChart: React.FC<TrendLineChartProps> = ({
  currentScore,
  weakTopics = ['Dynamic Programming', 'Graphs'],
  masteredCount = 8,
}) => {
  const [timeframe, setTimeframe] = useState<string>('Last 7 Days');

  // Compute point heights based on currentScore
  const scoreVal = currentScore > 0 ? currentScore : 72;

  // Weak topic names string for takeaway
  const weakSummary = weakTopics.length > 0 ? weakTopics.slice(0, 2).join(' and ') : 'Algorithms and Trees';

  return (
    <div className="lg:col-span-8 bg-white rounded-2xl p-6 border border-[#e8edf5] card-shadow flex flex-col justify-between">
      <div className="flex items-center justify-between pb-4 border-b border-slate-100">
        <div>
          <h2 className="text-base font-bold text-slate-800">Learning Progress Overview</h2>
          <p className="text-xs text-slate-400">Daily learning mastery tracking curve</p>
        </div>
        <div className="relative">
          <select
            value={timeframe}
            onChange={(e) => setTimeframe(e.target.value)}
            className="text-xs font-semibold bg-slate-50 border border-slate-200 text-slate-600 rounded-xl px-3 py-1.5 pr-7 appearance-none focus:outline-none focus:ring-1 focus:ring-blue-500 cursor-pointer"
          >
            <option>Last 7 Days</option>
            <option>Last 14 Days</option>
            <option>Last 30 Days</option>
          </select>
          <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-400">
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path d="M19 9l-7 7-7-7" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
            </svg>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-6 pt-4 items-center">
        {/* Line Graph with SVG (Apr 16 - Apr 22) */}
        <div className="md:col-span-8 relative">
          <div className="h-56 w-full flex flex-col justify-between">
            <svg className="w-full h-full overflow-visible" data-purpose="trend-line-chart" viewBox="0 0 500 220">
              <defs>
                <linearGradient id="trendAreaGradient" x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.25" />
                  <stop offset="100%" stopColor="#3b82f6" stopOpacity="0.0" />
                </linearGradient>
              </defs>

              {/* Horizontal Grid lines */}
              <line stroke="#f1f5f9" strokeDasharray="4" strokeWidth="1" x1="35" x2="480" y1="20" y2="20" />
              <line stroke="#f1f5f9" strokeDasharray="4" strokeWidth="1" x1="35" x2="480" y1="65" y2="65" />
              <line stroke="#f1f5f9" strokeDasharray="4" strokeWidth="1" x1="35" x2="480" y1="115" y2="115" />
              <line stroke="#f1f5f9" strokeWidth="1" x1="35" x2="480" y1="165" y2="165" />

              {/* Y-Axis labels */}
              <text fill="#94a3b8" fontSize="10" textAnchor="end" x="25" y="24">
                100%
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="end" x="25" y="69">
                75%
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="end" x="25" y="119">
                50%
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="end" x="25" y="169">
                25%
              </text>

              {/* Filled Area under Curve */}
              <path
                d="M 45,170 Q 115,160 185,165 T 325,120 T 395,100 T 465,70 L 465,170 L 45,170 Z"
                fill="url(#trendAreaGradient)"
              />

              {/* Main Blue Trend Line */}
              <path
                d="M 45,170 Q 115,160 185,165 T 325,120 T 395,100 T 465,70"
                fill="none"
                stroke="#3b82f6"
                strokeLinecap="round"
                strokeWidth="3"
              />

              {/* Points on curve */}
              <circle cx="45" cy="170" fill="#3b82f6" r="3.5" />
              <circle cx="115" cy="162" fill="#3b82f6" r="3.5" />
              <circle cx="185" cy="165" fill="#3b82f6" r="3.5" />
              <circle cx="255" cy="140" fill="#3b82f6" r="3.5" />
              <circle cx="325" cy="120" fill="#3b82f6" r="3.5" />
              <circle cx="395" cy="100" fill="#3b82f6" r="3.5" />

              {/* Highlighted Final Point on Apr 22 */}
              <circle cx="465" cy="70" fill="#ffffff" r="5" stroke="#2563eb" strokeWidth="3" />

              {/* Tooltip Pill Badge '72%' (as seen in Stitch screenshot) */}
              <g transform="translate(445, 38)">
                <rect fill="#2563eb" height="20" rx="6" width="40" x="0" y="0" />
                <text fill="#ffffff" fontSize="11" fontWeight="bold" textAnchor="middle" x="20" y="14">
                  {scoreVal}%
                </text>
              </g>

              {/* X-Axis Labels */}
              <text fill="#94a3b8" fontSize="10" textAnchor="middle" x="45" y="195">
                Apr 16
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="middle" x="115" y="195">
                Apr 17
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="middle" x="185" y="195">
                Apr 18
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="middle" x="255" y="195">
                Apr 19
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="middle" x="325" y="195">
                Apr 20
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="middle" x="395" y="195">
                Apr 21
              </text>
              <text fill="#94a3b8" fontSize="10" textAnchor="middle" x="465" y="195">
                Apr 22
              </text>
            </svg>
          </div>
        </div>

        {/* Right Sub-panel: Key Takeaways */}
        <div className="md:col-span-4 bg-slate-50/70 border border-slate-100 rounded-xl p-4 space-y-3.5" data-purpose="key-takeaways">
          <h3 className="text-xs font-bold text-slate-800 uppercase tracking-wider">Key Takeaways</h3>

          {/* Takeaway 1 */}
          <div className="flex items-start gap-2.5">
            <span className="w-6 h-6 rounded-md bg-emerald-100 text-emerald-600 flex items-center justify-center shrink-0 mt-0.5">
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <polyline points="23 6 13.5 15.5 8.5 10.5 1 18" />
                <polyline points="17 6 23 6 23 12" />
              </svg>
            </span>
            <p className="text-xs text-slate-600 leading-snug">
              Your performance has improved by <span className="font-bold text-slate-800">8% this week</span>.
            </p>
          </div>

          {/* Takeaway 2 */}
          <div className="flex items-start gap-2.5">
            <span className="w-6 h-6 rounded-md bg-blue-100 text-blue-600 flex items-center justify-center shrink-0 mt-0.5">
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <polyline points="20 6 9 17 4 12" />
              </svg>
            </span>
            <p className="text-xs text-slate-600 leading-snug">
              You completed <span className="font-bold text-slate-800">{masteredCount} topics</span> successfully.
            </p>
          </div>

          {/* Takeaway 3 */}
          <div className="flex items-start gap-2.5">
            <span className="w-6 h-6 rounded-md bg-amber-100 text-amber-600 flex items-center justify-center shrink-0 mt-0.5">
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                <path d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </span>
            <p className="text-xs text-slate-600 leading-snug">
              Focus on weak areas in <span className="font-bold text-slate-800">{weakSummary}</span>.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

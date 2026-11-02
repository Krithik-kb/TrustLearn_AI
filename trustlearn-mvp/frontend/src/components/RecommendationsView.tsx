import React, { useState } from 'react';
import type { RankingResponse, RankedResource } from '../types/api';
import { ControlledComparison } from './ControlledComparison';
import { TwoDimensionsMatrix } from './TwoDimensionsMatrix';

interface RecommendationsViewProps {
  rankingData: RankingResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh?: () => void;
}

export const RecommendationsView: React.FC<RecommendationsViewProps> = ({
  rankingData,
  loading,
  error,
  onRefresh,
}) => {
  const [selectedFormat, setSelectedFormat] = useState<string>('All Formats');
  const [viewMode, setViewMode] = useState<'cards' | 'comparison' | 'matrix'>('cards');

  const rankedItems = rankingData?.ranked_resources || [];

  return (
    <div className="tab-page p-6 space-y-6" id="tab-recommendations">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-800">Personalized Learning Recommendations</h2>
          <p className="text-sm text-slate-500">
            Ranked by Personalization Score with TrustScore reliability factors
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* View mode switcher */}
          <div className="flex items-center bg-slate-100 p-1 rounded-xl text-xs font-semibold">
            <button
              onClick={() => setViewMode('cards')}
              className={`px-3 py-1.5 rounded-lg transition-all ${
                viewMode === 'cards' ? 'bg-white text-blue-600 shadow-sm' : 'text-slate-600 hover:text-slate-800'
              }`}
            >
              Cards
            </button>
            <button
              onClick={() => setViewMode('comparison')}
              className={`px-3 py-1.5 rounded-lg transition-all ${
                viewMode === 'comparison' ? 'bg-white text-blue-600 shadow-sm' : 'text-slate-600 hover:text-slate-800'
              }`}
            >
              Side-by-Side
            </button>
            <button
              onClick={() => setViewMode('matrix')}
              className={`px-3 py-1.5 rounded-lg transition-all ${
                viewMode === 'matrix' ? 'bg-white text-blue-600 shadow-sm' : 'text-slate-600 hover:text-slate-800'
              }`}
            >
              Decision Matrix
            </button>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-500">Filter format:</span>
            <select
              value={selectedFormat}
              onChange={(e) => setSelectedFormat(e.target.value)}
              className="text-xs font-medium bg-white border border-slate-200 rounded-xl px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            >
              <option>All Formats</option>
              <option>Video Tutorials</option>
              <option>Practice Sets</option>
              <option>Reading Notes</option>
            </select>
          </div>
        </div>
      </div>

      {/* Active Ranking Policy summary banner */}
      {rankingData?.ranking_policy_summary && (
        <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl text-xs text-blue-800 flex items-center justify-between">
          <span>
            <strong>⚙️ Ranking Policy:</strong> {rankingData.ranking_policy_summary}
          </span>
          {onRefresh && (
            <button onClick={onRefresh} className="text-blue-600 hover:text-blue-800 font-bold underline ml-2">
              Refresh
            </button>
          )}
        </div>
      )}

      {/* View Mode Switching */}
      {viewMode === 'comparison' && (
        <div className="bg-white p-6 rounded-2xl border border-slate-200/80 card-shadow">
          <ControlledComparison resources={rankedItems} />
        </div>
      )}

      {viewMode === 'matrix' && (
        <TwoDimensionsMatrix activeStatus={rankedItems[0]?.integration_status} />
      )}

      {viewMode === 'cards' && (
        <>
          {loading ? (
            <div className="p-12 text-center bg-white rounded-2xl border border-slate-200/80 card-shadow">
              <div className="inline-block w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mb-3" />
              <p className="text-sm font-semibold text-slate-600">
                Evaluating candidate learning resources via PS-4 and PS-2 ranking engines...
              </p>
            </div>
          ) : error ? (
            <div className="p-6 bg-rose-50 border border-rose-200 rounded-2xl text-rose-700 text-sm">
              <h4 className="font-bold mb-1">Recommendation Engine Notice</h4>
              <p>{error}</p>
            </div>
          ) : rankedItems.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {rankedItems.map((item: RankedResource) => {
                const trustVal = Math.round(item.trust_score * 100);
                const pVal = Math.round(item.personalization_score * 100);
                const isHighTrust = item.trust_score >= 0.85;
                const isModerateTrust = item.trust_score >= 0.7 && item.trust_score < 0.85;

                return (
                  <div
                    key={item.content_id}
                    className="bg-white rounded-2xl p-5 border border-slate-200/80 card-shadow flex flex-col justify-between hover:shadow-md transition-all"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        {isHighTrust ? (
                          <span className="px-2.5 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full text-[11px] font-bold flex items-center gap-1">
                            <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
                              <path
                                clipRule="evenodd"
                                d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
                                fillRule="evenodd"
                              />
                            </svg>
                            High Trust ({trustVal}%)
                          </span>
                        ) : isModerateTrust ? (
                          <span className="px-2.5 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-full text-[11px] font-bold flex items-center gap-1">
                            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                              <path d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" strokeLinecap="round" strokeLinejoin="round" />
                            </svg>
                            Moderate Trust ({trustVal}%)
                          </span>
                        ) : (
                          <span className="px-2.5 py-1 bg-slate-100 text-slate-700 border border-slate-200 rounded-full text-[11px] font-bold">
                            {item.integration_status.replace(/_/g, ' ')}
                          </span>
                        )}

                        <span className="text-xs font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded-md">
                          Rank #{item.rank}
                        </span>
                      </div>

                      <h3 className="font-bold text-slate-800 text-base leading-snug">{item.title}</h3>
                      <p className="text-xs text-slate-500 leading-relaxed">
                        {item.ranking_reason || 'Targeted to strengthen topic mastery and close identified knowledge gaps.'}
                      </p>

                      <div className="pt-2 flex flex-wrap gap-2 text-[11px]">
                        <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">
                          Topic: {item.topic_name}
                        </span>
                        <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">
                          Status: {item.integration_status}
                        </span>
                      </div>
                    </div>

                    <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-between">
                      <span className="text-xs text-slate-500">
                        Personalization match: <strong className="text-slate-800">{pVal}%</strong>
                      </span>
                      <button
                        onClick={() => alert(`Starting content: ${item.title}`)}
                        className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors cursor-pointer"
                      >
                        Start Learning
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {/* Default Fallback Cards if no candidates loaded */}
              <div className="bg-white rounded-2xl p-5 border border-slate-200/80 card-shadow flex flex-col justify-between hover:shadow-md transition-all">
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="px-2.5 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full text-[11px] font-bold flex items-center gap-1">
                      <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
                        <path clipRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" fillRule="evenodd" />
                      </svg>
                      High Trust (94%)
                    </span>
                    <span className="text-xs font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded-md">Rank #1</span>
                  </div>
                  <h3 className="font-bold text-slate-800 text-base leading-snug">Graph Traversal: Dijkstra&apos;s Algorithm Visualized</h3>
                  <p className="text-xs text-slate-500 leading-relaxed">
                    Targeted to strengthen your Graphs score (58%). Includes interactive memory tracing and complexity analysis.
                  </p>
                  <div className="pt-2 flex flex-wrap gap-2 text-[11px]">
                    <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">Format: Interactive Simulation</span>
                    <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">Difficulty: Intermediate</span>
                  </div>
                </div>
                <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-between">
                  <span className="text-xs text-slate-500">Personalization match: <strong className="text-slate-800">98%</strong></span>
                  <button className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors">Start Learning</button>
                </div>
              </div>

              <div className="bg-white rounded-2xl p-5 border border-slate-200/80 card-shadow flex flex-col justify-between hover:shadow-md transition-all">
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="px-2.5 py-1 bg-blue-50 text-blue-700 border border-blue-200 rounded-full text-[11px] font-bold flex items-center gap-1">
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                        <path d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                      Moderate Trust (81%)
                    </span>
                    <span className="text-xs font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded-md">Rank #2</span>
                  </div>
                  <h3 className="font-bold text-slate-800 text-base leading-snug">Dynamic Programming: 0/1 Knapsack &amp; Memoization</h3>
                  <p className="text-xs text-slate-500 leading-relaxed">
                    Addresses weak area (45%). Step-by-step breakdown of optimal substructure and overlapping subproblems.
                  </p>
                  <div className="pt-2 flex flex-wrap gap-2 text-[11px]">
                    <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">Format: Practice Problem Set</span>
                    <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">Difficulty: Advanced</span>
                  </div>
                </div>
                <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-between">
                  <span className="text-xs text-slate-500">Personalization match: <strong className="text-slate-800">95%</strong></span>
                  <button className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors">Start Learning</button>
                </div>
              </div>

              <div className="bg-white rounded-2xl p-5 border border-slate-200/80 card-shadow flex flex-col justify-between hover:shadow-md transition-all">
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="px-2.5 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full text-[11px] font-bold flex items-center gap-1">
                      <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
                        <path clipRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" fillRule="evenodd" />
                      </svg>
                      High Trust (91%)
                    </span>
                    <span className="text-xs font-bold text-blue-600 bg-blue-50 px-2 py-0.5 rounded-md">Rank #3</span>
                  </div>
                  <h3 className="font-bold text-slate-800 text-base leading-snug">Binary Search Trees &amp; Self-Balancing AVL Trees</h3>
                  <p className="text-xs text-slate-500 leading-relaxed">
                    Reinforces Trees understanding from 65% up to 80% mastery target.
                  </p>
                  <div className="pt-2 flex flex-wrap gap-2 text-[11px]">
                    <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">Format: Video Lecture</span>
                    <span className="bg-slate-100 text-slate-600 px-2 py-0.5 rounded">Difficulty: Intermediate</span>
                  </div>
                </div>
                <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-between">
                  <span className="text-xs text-slate-500">Personalization match: <strong className="text-slate-800">89%</strong></span>
                  <button className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors">Start Learning</button>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

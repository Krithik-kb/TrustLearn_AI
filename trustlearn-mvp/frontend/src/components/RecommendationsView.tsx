import React, { useEffect, useState } from 'react';
import type {
  RecommendationHistoryResponseV1,
  RankingResponse,
  RankedResource,
} from '../types/api';
import { fetchRecommendationHistory } from '../services/api';
import { ControlledComparison } from './ControlledComparison';
import { TwoDimensionsMatrix } from './TwoDimensionsMatrix';
import { ExplainabilityPanel } from './ExplainabilityPanel';

interface RecommendationsViewProps {
  studentId?: string;
  rankingData: RankingResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh?: () => void;
  selectedScenarioId?: string;
  onSelectScenario?: (scenarioId: string) => void;
  scenarios?: Array<{ id: string; name: string }>;
  onStartLearning?: (resource: RankedResource) => void | Promise<void>;
  onViewContent?: (contentId: string) => void | Promise<void>;
  assessmentRefreshNote?: string | null;
}

export const RecommendationsView: React.FC<RecommendationsViewProps> = ({
  studentId = '',
  rankingData,
  loading,
  error,
  onRefresh,
  selectedScenarioId,
  onSelectScenario,
  scenarios,
  onStartLearning,
  onViewContent,
  assessmentRefreshNote = null,
}) => {
  const [selectedFormat, setSelectedFormat] = useState<string>('all');
  const [viewMode, setViewMode] = useState<'cards' | 'comparison' | 'matrix'>('cards');
  const [expandedCardIds, setExpandedCardIds] = useState<Record<string, boolean>>({});
  const [history, setHistory] = useState<RecommendationHistoryResponseV1 | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  useEffect(() => {
    if (!studentId) {
      setHistory(null);
      setHistoryError(null);
      return;
    }
    let active = true;
    setHistoryLoading(true);
    setHistoryError(null);
    void fetchRecommendationHistory(studentId, { limit: 5, offset: 0 })
      .then((data) => {
        if (active) setHistory(data);
      })
      .catch((err: unknown) => {
        if (active) setHistory(null);
        if (active) setHistoryError(err instanceof Error ? err.message : 'Unable to load recommendation history.');
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });
    return () => {
      active = false;
    };
  }, [studentId, rankingData]);

  const toggleExplainability = (contentId: string) => {
    const opening = !expandedCardIds[contentId];
    setExpandedCardIds((prev) => ({
      ...prev,
      [contentId]: opening,
    }));
    if (opening && onViewContent) {
      void onViewContent(contentId);
    }
  };

  const rankedItems = rankingData?.ranked_resources || [];
  const filteredItems =
    selectedFormat === 'all'
      ? rankedItems
      : rankedItems.filter((item) => {
          const itemFormat = (
            item.content_type ||
            item.integration_detail?.content_type ||
            ''
          ).toLowerCase();
          return itemFormat === selectedFormat;
        });

  return (
    <div
      className="tab-page p-gutter-md lg:p-gutter-lg max-w-[1440px] w-full mx-auto flex flex-col gap-gutter-lg"
      id="tab-recommendations"
    >
      {/* Header Banner with 3D Learning-Path Placeholder */}
      <section className="bg-light-surface rounded-xl border border-light-outline-variant p-gutter-lg shadow-sm grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-center">
        <div className="lg:col-span-9 flex flex-col gap-2">
          <span className="self-start px-3 py-1 rounded-full bg-light-surface-container text-light-primary font-label text-label-md">
            Explainable Adaptive Engine
          </span>
          <h2 className="font-display text-display-lg-mobile md:text-display-lg text-light-on-surface">
            Personalized Learning Recommendations
          </h2>
          <p className="font-body text-body-lg text-light-on-surface-variant max-w-prose">
            Ranked by Personalization Score with TrustScore reliability factors and prerequisite mastery alignment.
          </p>
        </div>

        {/* Dedicated 3D Asset Placeholder 2: Learning-Path */}
        <div className="lg:col-span-3 flex justify-center">
          <div
            data-3d-slot="recommendations-learning-path"
            data-asset-type="glb-gltf-or-png"
            className="w-full max-w-[220px] h-36 rounded-xl bg-light-surface-container border border-light-outline-variant flex flex-col items-center justify-center p-3"
          >
            <svg viewBox="0 0 180 90" className="w-36 h-20" aria-label="3D Learning Path Placeholder">
              <path d="M 30 65 Q 90 15 150 30" fill="none" stroke="#3A6EA5" strokeWidth="3" strokeDasharray="5 4" />
              <circle cx="30" cy="65" r="12" fill="#E6F7F5" stroke="#0F766E" strokeWidth="2" />
              <circle cx="90" cy="36" r="14" fill="#D2E4FF" stroke="#1B558B" strokeWidth="2" />
              <circle cx="150" cy="30" r="12" fill="#F1EEFF" stroke="#6D4AFF" strokeWidth="2" />
            </svg>
            <span className="font-mono text-label-sm text-light-outline">3D Learning Path · GLB Ready</span>
          </div>
        </div>
      </section>

      {assessmentRefreshNote && (
        <div className="p-3 bg-status-teal-container border border-light-outline-variant rounded-lg text-xs text-on-status-teal-container font-medium">
          {assessmentRefreshNote}
        </div>
      )}

      {/* Filter & View Mode Controls */}
      <section className="bg-light-surface rounded-lg border border-light-outline-variant p-gutter-md shadow-sm flex flex-wrap items-center justify-between gap-gutter-md">
        <div className="flex items-center bg-light-surface-variant p-1 rounded-lg text-xs font-semibold">
          <button
            type="button"
            onClick={() => setViewMode('cards')}
            className={`px-3 py-1.5 rounded-md transition-all cursor-pointer ${
              viewMode === 'cards' ? 'bg-light-surface text-light-primary shadow-sm' : 'text-light-on-surface-variant'
            }`}
          >
            Cards
          </button>
          <button
            type="button"
            onClick={() => setViewMode('comparison')}
            className={`px-3 py-1.5 rounded-md transition-all cursor-pointer ${
              viewMode === 'comparison' ? 'bg-light-surface text-light-primary shadow-sm' : 'text-light-on-surface-variant'
            }`}
          >
            Side-by-Side
          </button>
          <button
            type="button"
            onClick={() => setViewMode('matrix')}
            className={`px-3 py-1.5 rounded-md transition-all cursor-pointer ${
              viewMode === 'matrix' ? 'bg-light-surface text-light-primary shadow-sm' : 'text-light-on-surface-variant'
            }`}
          >
            Decision Matrix
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-light-on-surface-variant">Filter format:</span>
            <select
              value={selectedFormat}
              onChange={(e) => setSelectedFormat(e.target.value)}
              className="text-xs font-medium bg-light-surface border border-light-outline-variant rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-light-primary/20"
            >
              <option value="all">All Formats</option>
              <option value="article">Article</option>
              <option value="tutorial">Tutorial</option>
              <option value="practice">Practice</option>
              <option value="quiz">Quiz</option>
              <option value="video">Video</option>
            </select>
          </div>

          {scenarios && scenarios.length > 0 && onSelectScenario && (
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-light-on-surface-variant">Scenario:</span>
              <select
                value={selectedScenarioId || scenarios[0].id}
                onChange={(e) => onSelectScenario(e.target.value)}
                className="text-xs font-medium bg-light-surface border border-light-outline-variant rounded-md px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-light-primary/20"
              >
                {scenarios.map((sc) => (
                  <option key={sc.id} value={sc.id}>
                    {sc.name}
                  </option>
                ))}
              </select>
            </div>
          )}
          <section className="bg-light-surface rounded-xl border border-light-outline-variant p-gutter-md shadow-sm">
            <div className="flex items-center justify-between gap-3 mb-3">
              <h4 className="text-sm font-extrabold text-slate-900">Recent Recommendation History</h4>
              {studentId && (
                <button
                  type="button"
                  onClick={() => {
                    setHistoryLoading(true);
                    setHistoryError(null);
                    void fetchRecommendationHistory(studentId, { limit: 5, offset: 0 })
                      .then(setHistory)
                      .catch((err: unknown) => setHistoryError(err instanceof Error ? err.message : 'Unable to load history.'))
                      .finally(() => setHistoryLoading(false));
                  }}
                  className="px-3 py-1.5 border border-slate-200 rounded-lg text-xs font-bold"
                >
                  Retry
                </button>
              )}
            </div>
            {historyLoading && <p className="text-xs text-slate-500">Loading recommendation history...</p>}
            {!historyLoading && historyError && (
              <p className="text-xs text-rose-700">{historyError}</p>
            )}
            {!historyLoading && !historyError && (!history || history.items.length === 0) && (
              <p className="text-xs text-slate-500">No persisted recommendations yet.</p>
            )}
            {!historyLoading && !historyError && history && history.items.length > 0 && (
              <div className="space-y-2">
                {history.items.map((item) => (
                  <div key={item.recommendation_id} className="p-3 rounded-lg border border-slate-100 bg-warm-cream/40">
                    <p className="text-xs font-bold text-slate-800">
                      {new Date(item.generated_at).toLocaleString()}
                    </p>
                    <p className="text-xs text-slate-600 mt-1">
                      {item.recommendations.map((rec) => rec.title).join(' • ') || 'No items'}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      </section>

      {/* Active Ranking Policy summary banner */}
      {rankingData?.ranking_policy_summary && (
        <div className="p-3 bg-light-surface-container border border-light-outline-variant rounded-lg text-xs text-light-on-secondary-container flex items-center justify-between">
          <span>
            <strong>Ranking Policy:</strong> {rankingData.ranking_policy_summary}
          </span>
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              className="text-light-primary hover:underline font-bold ml-2 cursor-pointer"
            >
              Refresh
            </button>
          )}
        </div>
      )}

      {/* Loading, Error, and View Mode Switching */}
      {loading ? (
        <div className="p-12 text-center bg-light-surface rounded-xl border border-light-outline-variant shadow-sm">
          <div className="inline-block w-8 h-8 border-4 border-light-primary border-t-transparent rounded-full animate-spin mb-3" />
          <p className="text-sm font-semibold text-light-on-surface-variant">
            Evaluating candidate learning resources via PS-4 and PS-2 ranking engines...
          </p>
        </div>
      ) : error ? (
        <div className="p-6 bg-light-error-container border border-light-error rounded-xl text-light-on-error-container text-sm space-y-2">
          <h4 className="font-bold mb-1">Recommendation Engine Notice</h4>
          <p>{error}</p>
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              className="px-4 py-1.5 bg-light-error text-light-on-error rounded-md text-xs font-bold cursor-pointer"
            >
              Retry
            </button>
          )}
        </div>
      ) : (
        <>
          {viewMode === 'comparison' && (
            <div className="bg-light-surface p-6 rounded-xl border border-light-outline-variant shadow-sm">
              <ControlledComparison resources={filteredItems} />
            </div>
          )}

          {viewMode === 'matrix' && (
            <TwoDimensionsMatrix activeStatus={filteredItems[0]?.integration_status} />
          )}

          {viewMode === 'cards' && (
            <>
              {filteredItems.length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-gutter-lg">
                  {filteredItems.map((item: RankedResource) => {
                    const trustDisplay = item.trust_score.toFixed(1);
                    const pVal = Math.round(item.personalization_score * 100);
                    const trustStatus = item.integration_detail?.trust?.status;
                    const isHighTrust =
                      trustStatus === 'HIGH_TRUST' || (!trustStatus && item.trust_score >= 90);
                    const isModerateTrust =
                      trustStatus === 'MODERATE_TRUST' ||
                      (!trustStatus && item.trust_score >= 70 && item.trust_score < 90);
                    const isContradiction = item.integration_status === 'CONTRADICTION_WARNING';
                    const isUnavailable = trustStatus === 'CLAIM_DATA_UNAVAILABLE';
                    const isExpanded = Boolean(expandedCardIds[item.content_id]);

                    return (
                      <article
                        key={item.content_id}
                        className="bg-light-surface rounded-lg p-gutter-lg border border-light-outline-variant shadow-sm flex flex-col justify-between gap-gutter-md"
                      >
                        <div className="space-y-3">
                          <div className="flex items-center justify-between gap-2">
                            {isHighTrust ? (
                              <span className="px-2.5 py-1 bg-status-green-container text-on-status-green-container rounded-full text-[11px] font-bold">
                                High Trust ({trustDisplay}/100)
                              </span>
                            ) : isModerateTrust ? (
                              <span className="px-2.5 py-1 bg-light-surface-container text-light-primary rounded-full text-[11px] font-bold">
                                Moderate Trust ({trustDisplay}/100)
                              </span>
                            ) : isContradiction ? (
                              <span className="px-2.5 py-1 bg-light-error-container text-light-on-error-container rounded-full text-[11px] font-bold">
                                Contradiction Warning ({trustDisplay}/100)
                              </span>
                            ) : (
                              <span className="px-2.5 py-1 bg-light-surface-variant text-light-on-surface-variant rounded-full text-[11px] font-bold">
                                {isUnavailable
                                  ? 'Claims Unavailable'
                                  : `${(trustStatus || item.integration_status).replace(/_/g, ' ')} (${trustDisplay}/100)`}
                              </span>
                            )}

                            <span className="text-xs font-bold text-light-primary bg-light-surface-container px-2 py-0.5 rounded-md">
                              Rank #{item.rank}
                            </span>
                          </div>

                          <h3 className="font-headline text-headline-md text-light-on-surface leading-snug">
                            {item.title}
                          </h3>
                          <p className="font-body text-body-md text-light-on-surface-variant leading-relaxed">
                            {item.ranking_reason ||
                              'Targeted to strengthen topic mastery and close identified knowledge gaps.'}
                          </p>

                          <div className="pt-1 flex flex-wrap gap-2 text-[11px]">
                            <span className="bg-light-surface-variant text-light-on-surface-variant px-2 py-0.5 rounded">
                              Topic: {item.topic_name}
                            </span>
                            {item.content_type && (
                              <span className="bg-status-purple-container text-on-status-purple-container px-2 py-0.5 rounded capitalize">
                                Format: {item.content_type}
                              </span>
                            )}
                            <span className="bg-light-surface-container text-light-primary px-2 py-0.5 rounded">
                              Status: {item.integration_status}
                            </span>
                          </div>
                        </div>

                        <div className="space-y-3">
                          <div className="pt-3 border-t border-light-outline-variant flex items-center justify-between">
                            <span className="text-xs text-light-on-surface-variant">
                              Personalization match: <strong className="text-light-on-surface">{pVal}%</strong>
                            </span>
                            <button
                              type="button"
                              onClick={() => {
                                if (onStartLearning) {
                                  void onStartLearning(item);
                                } else {
                                  alert(`Starting content: ${item.title}`);
                                }
                              }}
                              className="px-3.5 py-1.5 bg-light-primary hover:bg-light-primary-container text-light-on-primary rounded-md text-xs font-bold transition-colors cursor-pointer"
                            >
                              Start Learning
                            </button>
                          </div>

                          <div className="pt-3 border-t border-light-outline-variant">
                            <button
                              type="button"
                              onClick={() => toggleExplainability(item.content_id)}
                              aria-expanded={isExpanded}
                              className="w-full flex items-center justify-between text-xs font-semibold text-light-primary hover:underline cursor-pointer"
                            >
                              <span>Why this recommendation?</span>
                              <span>{isExpanded ? '▲' : '▼'}</span>
                            </button>

                            {isExpanded && (
                              <div className="mt-3">
                                <ExplainabilityPanel resource={item} />
                              </div>
                            )}
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              ) : rankedItems.length > 0 ? (
                <div className="p-8 text-center bg-light-surface rounded-xl border border-light-outline-variant shadow-sm space-y-3">
                  <p className="text-sm font-semibold text-light-on-surface">
                    No recommendations match the selected format ({selectedFormat}).
                  </p>
                  <button
                    type="button"
                    onClick={() => setSelectedFormat('all')}
                    className="px-4 py-2 bg-light-primary hover:bg-light-primary-container text-light-on-primary rounded-md text-xs font-bold transition-colors cursor-pointer"
                  >
                    Show All Formats
                  </button>
                </div>
              ) : (
                <div className="p-8 text-center bg-light-surface rounded-xl border border-light-outline-variant shadow-sm">
                  <p className="text-sm font-semibold text-light-on-surface-variant">
                    No ranked recommendations available for the selected student and scenario.
                  </p>
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
};

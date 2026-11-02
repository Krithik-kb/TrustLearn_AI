import React, { useState } from 'react';
import type { RankedResource } from '../types/api';
import { PersonalizationScore } from './PersonalizationScore';
import { TrustScore } from './TrustScore';
import { RecommendationState } from './RecommendationState';
import { ExplainabilityPanel } from './ExplainabilityPanel';

interface RecommendationCardProps {
  resource: RankedResource;
}

export const RecommendationCard: React.FC<RecommendationCardProps> = ({ resource }) => {
  const [showExplainability, setShowExplainability] = useState<boolean>(false);

  const {
    rank,
    content_id,
    title,
    topic_name,
    personalization_score,
    trust_score,
    integration_status,
    ranking_score,
    safety_penalty_applied,
    ranking_reason,
    integration_detail,
  } = resource;

  const isContradiction = integration_status === 'CONTRADICTION_WARNING';

  return (
    <div className={`recommendation-card ${isContradiction ? 'contradiction-card' : ''}`}>
      <div className="card-top-bar">
        <div className="rank-badge-group">
          <span className={`rank-number ${rank === 1 ? 'rank-top' : ''}`}>#{rank}</span>
          <span className="content-id-tag">{content_id}</span>
        </div>
        <RecommendationState status={integration_status} />
      </div>

      <div className="card-body">
        <div className="content-metadata-row">
          <h3 className="content-title">{title}</h3>
          <div className="meta-tags-list">
            <span className="meta-tag topic">{topic_name}</span>
            <span className="meta-tag difficulty">
              {integration_detail?.trust?.claims_evaluated > 0
                ? `${integration_detail.trust.claims_evaluated} Claims Evaluated`
                : 'No Claims Evaluated'}
            </span>
          </div>
        </div>

        <div className="dual-scores-row">
          <div className="score-column">
            <PersonalizationScore
              score={personalization_score}
              factors={integration_detail?.personalization?.factors}
            />
          </div>
          <div className="score-column">
            <TrustScore
              score={trust_score}
              status={integration_detail?.trust?.status || 'CLAIM_DATA_UNAVAILABLE'}
              evidenceCoverage={integration_detail?.trust?.evidence_coverage}
              claimsEvaluated={integration_detail?.trust?.claims_evaluated}
            />
          </div>
        </div>

        <div className="ranking-score-banner">
          <div className="ranking-score-metric">
            <span className="metric-label">M7 Final Ranking Score:</span>
            <span className="metric-value font-mono">{(ranking_score * 100).toFixed(2)}%</span>
            <span className="metric-raw">({ranking_score.toFixed(4)})</span>
          </div>
          {safety_penalty_applied > 0 && (
            <div className="safety-penalty-tag">
              <span>Safety Penalty:</span>
              <strong>-{safety_penalty_applied.toFixed(2)}</strong>
            </div>
          )}
        </div>

        <div className="reasoning-box">
          <div className="reasoning-header">
            <span className="reason-icon">💡</span>
            <strong>Engine Rationale:</strong>
          </div>
          <p className="reasoning-text">{ranking_reason}</p>
        </div>

        <div className="card-actions-bar">
          <button
            className={`explainability-toggle-btn ${showExplainability ? 'active' : ''}`}
            onClick={() => setShowExplainability(!showExplainability)}
            aria-expanded={showExplainability}
          >
            <span>🔍 Why this recommendation?</span>
            <span className="toggle-arrow">{showExplainability ? '▲' : '▼'}</span>
          </button>
        </div>

        {showExplainability && (
          <ExplainabilityPanel resource={resource} />
        )}
      </div>
    </div>
  );
};

import React, { useState } from 'react';
import type { RankedResource } from '../types/api';
import { RecommendationState } from './RecommendationState';

interface ControlledComparisonProps {
  resources: RankedResource[];
}

export const ControlledComparison: React.FC<ControlledComparisonProps> = ({ resources }) => {
  const [idxA, setIdxA] = useState<number>(0);
  const [idxB, setIdxB] = useState<number>(1);

  if (resources.length < 2) {
    return (
      <div className="comparison-placeholder">
        <p>At least 2 candidate resources are required for side-by-side comparative evaluation.</p>
      </div>
    );
  }

  const resA = resources[idxA] || resources[0];
  const resB = resources[idxB] || resources[1];

  // Derive comparison analysis text using actual backend values
  const generateComparisonAnalysis = (a: RankedResource, b: RankedResource) => {
    if (a.ranking_score > b.ranking_score) {
      if (b.safety_penalty_applied > 0) {
        return (
          <>
            <strong>Key Ranking Insight:</strong> Resource <code>{a.content_id}</code> outranked Resource <code>{b.content_id}</code> because Resource <code>{b.content_id}</code> incurred a <strong>-{b.safety_penalty_applied.toFixed(2)} safety penalty</strong> due to {b.integration_status === 'CONTRADICTION_WARNING' ? 'a factual contradiction warning' : 'reliability concerns'}, proving that high personalization score cannot override factual unreliability.
          </>
        );
      }
      return (
        <>
          <strong>Key Ranking Insight:</strong> Resource <code>{a.content_id}</code> (Rank #{a.rank}) outranked Resource <code>{b.content_id}</code> (Rank #{b.rank}) due to higher overall combined Personalization Score ({(a.personalization_score * 100).toFixed(1)}%) and TrustScore ({a.trust_score.toFixed(1)}/100).
        </>
      );
    } else if (a.ranking_score === b.ranking_score) {
      return (
        <>
          <strong>Key Ranking Insight:</strong> Both resources achieved identical calculated ranking scores ({a.ranking_score.toFixed(4)}). Deterministic tie-breaker ordered <code>{a.content_id}</code> higher based on TrustScore or Content ID lexicographical tie-breaker.
        </>
      );
    } else {
      return (
        <>
          <strong>Key Ranking Insight:</strong> Resource <code>{b.content_id}</code> outranked Resource <code>{a.content_id}</code>.
        </>
      );
    }
  };

  return (
    <div className="controlled-comparison-container">
      <div className="comparison-header">
        <div className="comp-title-group">
          <span className="comp-icon">⚔️</span>
          <div>
            <h3 className="comp-title">Controlled Side-by-Side Candidate Comparison</h3>
            <p className="comp-subtitle">
              Compare candidate resources across Personalization and TrustScore dimensions to observe ranking safety penalties in real-time.
            </p>
          </div>
        </div>
      </div>

      {/* EDUCATIONAL BANNER */}
      <div className="why-both-banner">
        <div className="banner-icon">💡</div>
        <div className="banner-text">
          <strong>Why TrustLearn checks both:</strong>
          <p>
            Personalization tells us whether content fits the learner's topic gap and difficulty. Verification tells us whether the content is supported by available evidence. TrustLearn evaluates both before recommending.
          </p>
        </div>
      </div>

      {/* CANDIDATE SELECTORS ROW */}
      <div className="comparison-selectors-row">
        <div className="selector-box">
          <label>Candidate A:</label>
          <select
            value={idxA}
            onChange={(e) => setIdxA(Number(e.target.value))}
            className="custom-select"
          >
            {resources.map((r, i) => (
              <option key={r.content_id} value={i}>
                #{r.rank} - {r.title} ({r.content_id})
              </option>
            ))}
          </select>
        </div>

        <div className="vs-badge">VS</div>

        <div className="selector-box">
          <label>Candidate B:</label>
          <select
            value={idxB}
            onChange={(e) => setIdxB(Number(e.target.value))}
            className="custom-select"
          >
            {resources.map((r, i) => (
              <option key={r.content_id} value={i}>
                #{r.rank} - {r.title} ({r.content_id})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* COMPARISON CARDS GRID */}
      <div className="comparison-grid">
        {/* CARD A */}
        <div className={`comp-card ${resA.rank === 1 ? 'winner' : ''}`}>
          <div className="comp-card-header">
            <span className="comp-rank">#{resA.rank}</span>
            <h4 className="comp-card-title">{resA.title}</h4>
            <span className="comp-content-id">{resA.content_id}</span>
          </div>

          <div className="comp-status-row">
            <RecommendationState status={resA.integration_status} />
          </div>

          <div className="comp-metrics-list">
            <div className="comp-metric-item">
              <span className="metric-name">Personalization Score</span>
              <div className="metric-bar-wrap">
                <div className="metric-bar p-fill" style={{ width: `${resA.personalization_score * 100}%` }}></div>
              </div>
              <strong className="p-text">{(resA.personalization_score * 100).toFixed(2)}%</strong>
            </div>

            <div className="comp-metric-item">
              <span className="metric-name">TrustScore</span>
              <div className="metric-bar-wrap">
                <div className="metric-bar t-fill" style={{ width: `${resA.trust_score}%` }}></div>
              </div>
              <strong className="t-text">{resA.trust_score.toFixed(1)}/100</strong>
            </div>

            <div className="comp-metric-item highlight-row">
              <span className="metric-name">Final Ranking Score</span>
              <strong className="rank-text">{(resA.ranking_score * 100).toFixed(2)}%</strong>
            </div>

            {resA.safety_penalty_applied > 0 && (
              <div className="comp-metric-item penalty-row">
                <span className="metric-name">Safety Penalty</span>
                <strong className="penalty-text">-{resA.safety_penalty_applied.toFixed(2)}</strong>
              </div>
            )}
          </div>

          <p className="comp-rationale">{resA.ranking_reason}</p>
        </div>

        {/* CARD B */}
        <div className={`comp-card ${resB.rank === 1 ? 'winner' : ''}`}>
          <div className="comp-card-header">
            <span className="comp-rank">#{resB.rank}</span>
            <h4 className="comp-card-title">{resB.title}</h4>
            <span className="comp-content-id">{resB.content_id}</span>
          </div>

          <div className="comp-status-row">
            <RecommendationState status={resB.integration_status} />
          </div>

          <div className="comp-metrics-list">
            <div className="comp-metric-item">
              <span className="metric-name">Personalization Score</span>
              <div className="metric-bar-wrap">
                <div className="metric-bar p-fill" style={{ width: `${resB.personalization_score * 100}%` }}></div>
              </div>
              <strong className="p-text">{(resB.personalization_score * 100).toFixed(2)}%</strong>
            </div>

            <div className="comp-metric-item">
              <span className="metric-name">TrustScore</span>
              <div className="metric-bar-wrap">
                <div className="metric-bar t-fill" style={{ width: `${resB.trust_score}%` }}></div>
              </div>
              <strong className="t-text">{resB.trust_score.toFixed(1)}/100</strong>
            </div>

            <div className="comp-metric-item highlight-row">
              <span className="metric-name">Final Ranking Score</span>
              <strong className="rank-text">{(resB.ranking_score * 100).toFixed(2)}%</strong>
            </div>

            {resB.safety_penalty_applied > 0 && (
              <div className="comp-metric-item penalty-row">
                <span className="metric-name">Safety Penalty</span>
                <strong className="penalty-text">-{resB.safety_penalty_applied.toFixed(2)}</strong>
              </div>
            )}
          </div>

          <p className="comp-rationale">{resB.ranking_reason}</p>
        </div>
      </div>

      {/* ANALYSIS INSIGHT FOOTER */}
      <div className="comparison-insight-box">
        {generateComparisonAnalysis(resA, resB)}
      </div>
    </div>
  );
};

import React from 'react';
import type { RecommendationFactors } from '../types/api';

interface PersonalizationScoreProps {
  score: number;
  factors?: RecommendationFactors;
  compact?: boolean;
}

export const PersonalizationScore: React.FC<PersonalizationScoreProps> = ({
  score,
  factors,
  compact = false,
}) => {
  const percentage = (score * 100).toFixed(2);
  const progressWidth = Math.min(100, Math.max(0, score * 100));

  return (
    <div className={`personalization-score-component ${compact ? 'compact' : ''}`}>
      <div className="score-header">
        <div className="score-title-group">
          <span className="score-icon">🎯</span>
          <span className="score-label">Personalization Score</span>
        </div>
        <div className="score-value-group">
          <span className="score-percentage">{percentage}%</span>
          <span className="score-raw">({score.toFixed(4)})</span>
        </div>
      </div>

      <div className="progress-track">
        <div className="progress-fill personalization" style={{ width: `${progressWidth}%` }}></div>
      </div>

      {factors && !compact && (
        <div className="factor-breakdown-grid">
          <div className="factor-pill" title="Topic Relevance & Weakness Target">
            <span>Topic:</span>
            <strong>{(factors.topic_relevance * 100).toFixed(0)}%</strong>
          </div>
          <div className="factor-pill" title="Difficulty Appropriateness">
            <span>Difficulty:</span>
            <strong>{(factors.difficulty_fit * 100).toFixed(0)}%</strong>
          </div>
          <div className="factor-pill" title="Prerequisite Readiness">
            <span>Prereq:</span>
            <strong>{(factors.prerequisite_relevance * 100).toFixed(0)}%</strong>
          </div>
          <div className="factor-pill" title="Time Session Fit">
            <span>Time:</span>
            <strong>{(factors.time_fit * 100).toFixed(0)}%</strong>
          </div>
          <div className="factor-pill" title="Learning Style Preference Match">
            <span>Format:</span>
            <strong>{(factors.preference_match * 100).toFixed(0)}%</strong>
          </div>
        </div>
      )}
    </div>
  );
};

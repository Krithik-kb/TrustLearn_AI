import React from 'react';

interface TrustScoreProps {
  score: number;
  status: string;
  evidenceCoverage?: number;
  claimsEvaluated?: number;
  compact?: boolean;
}

export const TrustScore: React.FC<TrustScoreProps> = ({
  score,
  status,
  evidenceCoverage,
  claimsEvaluated,
  compact = false,
}) => {
  const getStatusColorClass = (s: string) => {
    switch (s) {
      case 'HIGH_TRUST':
        return 'trust-high';
      case 'MODERATE_TRUST':
        return 'trust-moderate';
      case 'LOW_TRUST':
        return 'trust-low';
      case 'VERY_LOW_TRUST':
        return 'trust-very-low';
      case 'CLAIM_DATA_UNAVAILABLE':
      default:
        return 'trust-unavailable';
    }
  };

  const formatStatusText = (s: string) => {
    switch (s) {
      case 'HIGH_TRUST':
        return 'High Trust';
      case 'MODERATE_TRUST':
        return 'Moderate Trust';
      case 'LOW_TRUST':
        return 'Low Trust';
      case 'VERY_LOW_TRUST':
        return 'Very Low Trust';
      case 'CLAIM_DATA_UNAVAILABLE':
        return 'Claims Unavailable';
      default:
        return s;
    }
  };

  const percentage = Math.min(100, Math.max(0, score));
  const colorClass = getStatusColorClass(status);

  return (
    <div className={`trust-score-component ${colorClass} ${compact ? 'compact' : ''}`}>
      <div className="score-header">
        <div className="score-title-group">
          <span className="score-icon">🛡️</span>
          <span className="score-label">TrustScore</span>
        </div>
        <div className="score-value-group">
          <span className="score-number">{score.toFixed(1)}</span>
          <span className="score-max">/100</span>
        </div>
      </div>

      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${percentage}%` }}></div>
      </div>

      <div className="score-footer">
        <span className={`status-badge ${colorClass}`}>{formatStatusText(status)}</span>
        {evidenceCoverage !== undefined && (
          <span className="coverage-info" title="Evidence Coverage Ratio">
            Coverage: {(evidenceCoverage * 100).toFixed(0)}% ({claimsEvaluated ?? 0} claims)
          </span>
        )}
      </div>
    </div>
  );
};

import React from 'react';

interface RecommendationStateProps {
  status: string;
}

export const RecommendationState: React.FC<RecommendationStateProps> = ({ status }) => {
  const getStateInfo = (s: string) => {
    switch (s) {
      case 'READY':
        return {
          label: 'READY',
          subtitle: 'Verified & Suitable',
          icon: '✅',
          className: 'state-ready',
        };
      case 'PERSONALIZED_LOW_TRUST':
        return {
          label: 'PERSONALIZED (LOW TRUST)',
          subtitle: 'Reliability Concern',
          icon: '⚠️',
          className: 'state-personalized-low-trust',
        };
      case 'TRUSTED_LOW_PERSONALIZATION':
        return {
          label: 'TRUSTED (LOW PERSONALIZATION)',
          subtitle: 'Pedagogical Mismatch',
          icon: 'ℹ️',
          className: 'state-trusted-low-personalization',
        };
      case 'LOW_PERSONALIZATION_LOW_TRUST':
        return {
          label: 'LOW SUITABILITY & LOW TRUST',
          subtitle: 'Double Concern',
          icon: '❌',
          className: 'state-low-low',
        };
      case 'CONTRADICTION_WARNING':
        return {
          label: 'CONTRADICTION WARNING',
          subtitle: 'Factual Contradiction Detected',
          icon: '🚨',
          className: 'state-contradiction',
        };
      case 'CLAIM_DATA_UNAVAILABLE':
      default:
        return {
          label: 'CLAIM DATA UNAVAILABLE',
          subtitle: 'Unverified Content',
          icon: '❓',
          className: 'state-unavailable',
        };
    }
  };

  const stateInfo = getStateInfo(status);

  return (
    <div className={`recommendation-state-badge ${stateInfo.className}`}>
      <span className="state-badge-icon">{stateInfo.icon}</span>
      <div className="state-badge-text">
        <span className="state-badge-main">{stateInfo.label}</span>
        <span className="state-badge-sub">{stateInfo.subtitle}</span>
      </div>
    </div>
  );
};

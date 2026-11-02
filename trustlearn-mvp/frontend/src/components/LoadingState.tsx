import React from 'react';

interface LoadingStateProps {
  message?: string;
}

export const LoadingState: React.FC<LoadingStateProps> = ({
  message = 'Evaluating candidates across Personalization & TrustScore engines...',
}) => {
  return (
    <div className="loading-state-container">
      <div className="spinner"></div>
      <p className="loading-message">{message}</p>
    </div>
  );
};

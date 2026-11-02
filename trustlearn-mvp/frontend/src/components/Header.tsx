import React from 'react';

interface HeaderProps {
  isConnected: boolean | null;
  version?: string;
  onRefreshHealth: () => void;
}

export const Header: React.FC<HeaderProps> = ({ isConnected, version = '0.7.0', onRefreshHealth }) => {
  return (
    <header className="app-header">
      <div className="header-brand">
        <div className="brand-logo-icon">TL</div>
        <div>
          <h1 className="header-title">TrustLearn</h1>
          <p className="header-subtitle">Personalized Learning. Evidence-Aware Recommendations.</p>
        </div>
      </div>
      <div className="header-actions">
        <div
          className={`status-pill ${
            isConnected === true ? 'connected' : isConnected === false ? 'disconnected' : 'checking'
          }`}
          onClick={onRefreshHealth}
          title="Click to re-check backend health"
        >
          <span className="status-dot"></span>
          <span className="status-text">
            {isConnected === true
              ? `Local AI Engine Connected (v${version})`
              : isConnected === false
              ? 'Local AI Engine Offline'
              : 'Connecting to AI Engine...'}
          </span>
        </div>
      </div>
    </header>
  );
};

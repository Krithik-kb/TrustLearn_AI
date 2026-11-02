import React from 'react';

interface TwoDimensionsMatrixProps {
  activeStatus?: string;
}

export const TwoDimensionsMatrix: React.FC<TwoDimensionsMatrixProps> = ({ activeStatus }) => {
  const getHighlightCell = (status?: string) => {
    switch (status) {
      case 'READY':
        return 'cell-high-high';
      case 'PERSONALIZED_LOW_TRUST':
      case 'CONTRADICTION_WARNING':
        return 'cell-high-low';
      case 'TRUSTED_LOW_PERSONALIZATION':
        return 'cell-low-high';
      case 'LOW_PERSONALIZATION_LOW_TRUST':
      case 'CLAIM_DATA_UNAVAILABLE':
      default:
        return 'cell-low-low';
    }
  };

  const activeCellClass = getHighlightCell(activeStatus);

  return (
    <div className="two-dimensions-container">
      <div className="matrix-header">
        <div className="matrix-title-group">
          <span className="matrix-icon">⚖️</span>
          <div>
            <h3 className="matrix-title">Two-Dimensional Recommendation Decision Model</h3>
            <p className="matrix-subtitle">
              Personalization and Reliability are evaluated as separate independent signals before ranking.
            </p>
          </div>
        </div>
      </div>

      <div className="matrix-grid-wrapper">
        <div className="axis-label-y">
          <span>HIGH</span>
          <span className="y-title">PERSONALIZATION</span>
          <span>LOW</span>
        </div>

        <div className="matrix-main">
          <div className="axis-label-x">
            <span className="x-title">RELIABILITY & TRUST</span>
            <div className="x-sub-labels">
              <span>LOW / UNVERIFIED</span>
              <span>HIGH TRUST</span>
            </div>
          </div>

          <div className="matrix-2x2-grid">
            {/* CELL 1: HIGH P + LOW T (WARNING) */}
            <div
              className={`matrix-cell cell-warning ${
                activeCellClass === 'cell-high-low' ? 'active-highlight' : ''
              }`}
            >
              <div className="cell-top">
                <span className="cell-badge warning">WARNING / NOT SAFE</span>
                {activeCellClass === 'cell-high-low' && <span className="active-dot">● Active</span>}
              </div>
              <p className="cell-state-name">PERSONALIZED_LOW_TRUST / CONTRADICTION</p>
              <p className="cell-desc">
                High student fit, BUT reliability concern or contradiction detected. Safety penalty applied.
              </p>
            </div>

            {/* CELL 2: HIGH P + HIGH T (READY) */}
            <div
              className={`matrix-cell cell-ready ${
                activeCellClass === 'cell-high-high' ? 'active-highlight' : ''
              }`}
            >
              <div className="cell-top">
                <span className="cell-badge ready">READY ✅</span>
                {activeCellClass === 'cell-high-high' && <span className="active-dot">● Active</span>}
              </div>
              <p className="cell-state-name">READY (Ideal Match)</p>
              <p className="cell-desc">
                High pedagogical match AND verified evidence-backed reliability. Top recommendation priority.
              </p>
            </div>

            {/* CELL 3: LOW P + LOW T (AVOID) */}
            <div
              className={`matrix-cell cell-avoid ${
                activeCellClass === 'cell-low-low' ? 'active-highlight' : ''
              }`}
            >
              <div className="cell-top">
                <span className="cell-badge avoid">REVIEW / AVOID</span>
                {activeCellClass === 'cell-low-low' && <span className="active-dot">● Active</span>}
              </div>
              <p className="cell-state-name">LOW_PERSONALIZATION_LOW_TRUST</p>
              <p className="cell-desc">
                Low pedagogical relevance and unverified/low factual reliability.
              </p>
            </div>

            {/* CELL 4: LOW P + HIGH T (TRUSTED LOW FIT) */}
            <div
              className={`matrix-cell cell-trusted-low ${
                activeCellClass === 'cell-low-high' ? 'active-highlight' : ''
              }`}
            >
              <div className="cell-top">
                <span className="cell-badge trusted-low">TRUSTED (LOW FIT)</span>
                {activeCellClass === 'cell-low-high' && <span className="active-dot">● Active</span>}
              </div>
              <p className="cell-state-name">TRUSTED_LOW_PERSONALIZATION</p>
              <p className="cell-desc">
                Factually reliable content, but low pedagogical alignment for current student mastery state.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

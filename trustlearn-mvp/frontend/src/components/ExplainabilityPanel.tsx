import React from 'react';
import type { RankedResource } from '../types/api';
import { RecommendationState } from './RecommendationState';

interface ExplainabilityPanelProps {
  resource: RankedResource;
}

export const ExplainabilityPanel: React.FC<ExplainabilityPanelProps> = ({ resource }) => {
  const {
    personalization_score,
    trust_score,
    integration_status,
    ranking_score,
    safety_penalty_applied,
    ranking_reason,
    integration_detail,
  } = resource;

  const pFactors = integration_detail?.personalization?.factors;
  const pExplanation = integration_detail?.personalization?.explanation;
  const tSummary = integration_detail?.trust;
  const iDecision = integration_detail?.integration;

  const isContradiction = integration_status === 'CONTRADICTION_WARNING';
  const isClaimUnavailable = integration_status === 'CLAIM_DATA_UNAVAILABLE';

  // Presentation labels for decision states
  const getStateExplanationText = (status: string) => {
    switch (status) {
      case 'READY':
        return 'Ideal Match: High pedagogical alignment and verified factual reliability.';
      case 'PERSONALIZED_LOW_TRUST':
        return 'Caution: Good learning fit, but reliability is below the trusted threshold.';
      case 'TRUSTED_LOW_PERSONALIZATION':
        return 'Reliable content, but it is not a strong fit for this student\'s current learning needs.';
      case 'LOW_PERSONALIZATION_LOW_TRUST':
        return 'Low learning fit and low reliability.';
      case 'CONTRADICTION_WARNING':
        return 'Critical Warning: Content contains factually contradicted assertions. Personalization score MUST NOT override reliability warnings.';
      case 'CLAIM_DATA_UNAVAILABLE':
      default:
        return 'Unverified State: Factual claims data is unavailable. Preserves 0.0 trust without assuming reliability.';
    }
  };

  return (
    <div className="explainability-panel">
      <div className="panel-section-header">
        <h4 className="explainability-title">🔍 Decision Explanation & Multi-Engine Signal Audit</h4>
        <p className="explainability-subtitle">
          Transparent breakdown of PS-4 Personalization Engine, PS-2 Verification Engine, and M6/M7 Ranking Safety Gates.
        </p>
      </div>

      {/* SECTION 1: PS-4 PERSONALIZATION */}
      <div className="explain-section ps4-section">
        <div className="section-header-row">
          <div className="section-title-group">
            <span className="engine-badge ps4">PS-4</span>
            <h5 className="section-heading">Personalization Engine</h5>
          </div>
          <span className="section-question">"Does this content fit this student?"</span>
        </div>

        <div className="score-summary-bar">
          <span>Overall Personalization Match:</span>
          <strong className="p-highlight font-mono">{(personalization_score * 100).toFixed(2)}%</strong>
        </div>

        {pExplanation && <p className="engine-explanation-text">{pExplanation}</p>}

        {pFactors && (
          <div className="factors-visual-list">
            <div className="factor-row">
              <span className="factor-name">Topic Relevance</span>
              <div className="factor-track">
                <div className="factor-fill" style={{ width: `${pFactors.topic_relevance * 100}%` }}></div>
              </div>
              <span className="factor-val">{(pFactors.topic_relevance * 100).toFixed(0)}%</span>
            </div>

            <div className="factor-row">
              <span className="factor-name">Difficulty Fit</span>
              <div className="factor-track">
                <div className="factor-fill" style={{ width: `${pFactors.difficulty_fit * 100}%` }}></div>
              </div>
              <span className="factor-val">{(pFactors.difficulty_fit * 100).toFixed(0)}%</span>
            </div>

            <div className="factor-row">
              <span className="factor-name">Prerequisite Fit</span>
              <div className="factor-track">
                <div className="factor-fill" style={{ width: `${pFactors.prerequisite_relevance * 100}%` }}></div>
              </div>
              <span className="factor-val">{(pFactors.prerequisite_relevance * 100).toFixed(0)}%</span>
            </div>

            <div className="factor-row">
              <span className="factor-name">Time Session Fit</span>
              <div className="factor-track">
                <div className="factor-fill" style={{ width: `${pFactors.time_fit * 100}%` }}></div>
              </div>
              <span className="factor-val">{(pFactors.time_fit * 100).toFixed(0)}%</span>
            </div>

            <div className="factor-row">
              <span className="factor-name">Format Preference</span>
              <div className="factor-track">
                <div className="factor-fill" style={{ width: `${pFactors.preference_match * 100}%` }}></div>
              </div>
              <span className="factor-val">{(pFactors.preference_match * 100).toFixed(0)}%</span>
            </div>

            {typeof pFactors.semantic_similarity === 'number' &&
              !Number.isNaN(pFactors.semantic_similarity) && (
                <div className="factor-row">
                  <span className="factor-name">Semantic Similarity</span>
                  <div className="factor-track">
                    <div
                      className="factor-fill"
                      style={{
                        width: `${Math.min(100, Math.max(0, pFactors.semantic_similarity * 100))}%`,
                      }}
                    ></div>
                  </div>
                  <span className="factor-val">{(pFactors.semantic_similarity * 100).toFixed(0)}%</span>
                </div>
              )}
          </div>
        )}
      </div>

      {/* SECTION 2: PS-2 EVIDENCE RELIABILITY */}
      <div className="explain-section ps2-section">
        <div className="section-header-row">
          <div className="section-title-group">
            <span className="engine-badge ps2">PS-2</span>
            <h5 className="section-heading">Evidence Reliability & TrustScore Engine</h5>
          </div>
          <span className="section-question">"Can the information in this content be trusted?"</span>
        </div>

        <div className="score-summary-bar">
          <span>Overall TrustScore:</span>
          <strong className="t-highlight font-mono">{trust_score.toFixed(1)} / 100</strong>
          <span className="status-mini-tag">{tSummary?.status || integration_status}</span>
        </div>

        {tSummary?.explanation && <p className="engine-explanation-text">{tSummary.explanation}</p>}

        {isClaimUnavailable ? (
          <div className="unavailable-warning-box">
            <strong>⚠️ Reliability Data Unavailable:</strong>
            <p>
              No explicit claim-level verification data was provided or extracted for this content item.
              The TrustScore Engine safely assigns <code>CLAIM_DATA_UNAVAILABLE</code> (0.0) without assuming unverified reliability.
            </p>
          </div>
        ) : (
          <div className="metrics-visual-grid">
            <div className="metric-box">
              <span className="m-label">Evidence Coverage</span>
              <span className="m-val">{((tSummary?.evidence_coverage ?? 0) * 100).toFixed(0)}%</span>
            </div>
            <div className="metric-box">
              <span className="m-label">Claims Evaluated</span>
              <span className="m-val">{tSummary?.claims_evaluated ?? 0}</span>
            </div>
          </div>
        )}
      </div>

      {/* CONTRADICTION WARNING BANNER */}
      {isContradiction && (
        <div className="contradiction-alert-box">
          <div className="alert-header">
            <span className="alert-icon">🚨</span>
            <strong>Contradiction Warning Detected</strong>
          </div>
          <p className="alert-body">
            This content matches the student's learning needs, but the reliability engine detected conflicting evidence verified against ground-truth data.
            A severe safety penalty (-{safety_penalty_applied.toFixed(2)}) was applied to prevent recommending contradicted assertions.
          </p>
        </div>
      )}

      {/* SECTION 3: CLAIM VERIFICATION AUDIT */}
      {!isClaimUnavailable && tSummary?.claim_results && tSummary.claim_results.length > 0 && (
        <div className="explain-section audit-section">
          <h5 className="section-heading">Claim-Level Verification Audit & Evidence Provenance</h5>
          <div className="claims-audit-container">
            {tSummary.claim_results.map((c, idx) => {
              const evidenceList = Array.isArray(c.evidence) ? c.evidence : [];
              return (
                <div key={idx} className={`audit-card ${c.predicted_label.toLowerCase()}`}>
                  <div className="audit-card-top">
                    <span className="audit-claim-text">"{c.claim}"</span>
                    <span className={`label-chip ${c.predicted_label.toLowerCase()}`}>{c.predicted_label}</span>
                  </div>
                  <p className="audit-claim-exp">{c.explanation}</p>
                  <div className="audit-metrics-row">
                    {typeof c.trust_score === 'number' && !Number.isNaN(c.trust_score) && (
                      <span>TrustScore: {c.trust_score.toFixed(1)}/100</span>
                    )}
                    <span>Support: {(c.evidence_support * 100).toFixed(0)}%</span>
                    <span>Relevance: {(c.evidence_relevance * 100).toFixed(0)}%</span>
                    <span>Source Authority: {(c.source_authority * 100).toFixed(0)}%</span>
                    <span>Consistency: {(c.verification_consistency * 100).toFixed(0)}%</span>
                    {typeof c.contradiction_penalty === 'number' && !Number.isNaN(c.contradiction_penalty) && (
                      <span className={c.contradiction_penalty > 0 ? 'text-rose-600 font-semibold' : undefined}>
                        Contradiction Penalty:{' '}
                        {c.contradiction_penalty > 0
                          ? `-${c.contradiction_penalty.toFixed(1)} pts`
                          : '0.0 pts'}
                      </span>
                    )}
                  </div>

                  <div className="mt-2.5 pt-2 border-t border-slate-200/70 space-y-1.5">
                    <div className="text-[11px] font-semibold text-slate-600">
                      Evidence Provenance ({evidenceList.length})
                    </div>
                    {evidenceList.length > 0 ? (
                      <div className="space-y-1.5">
                        {evidenceList.map((ev, evIdx) => {
                          const rawUrl = typeof ev.source_url === 'string' ? ev.source_url.trim() : '';
                          const hasValidUrl = Boolean(rawUrl && /^https?:\/\//i.test(rawUrl));
                          const relDisplay =
                            typeof ev.relevance_score === 'number' && !Number.isNaN(ev.relevance_score)
                              ? `${(ev.relevance_score * 100).toFixed(0)}%`
                              : '—';

                          return (
                            <div
                              key={ev.evidence_id || evIdx}
                              className="p-2 rounded-lg bg-slate-50 border border-slate-200/80 text-[11px] space-y-1"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-1.5">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  {ev.evidence_id && (
                                    <span className="font-mono font-semibold text-slate-700 bg-white border border-slate-200 px-1.5 py-0.5 rounded">
                                      {ev.evidence_id}
                                    </span>
                                  )}
                                  <span className="font-semibold text-slate-700">
                                    {ev.source_name || 'Unknown source'}
                                  </span>
                                </div>
                                <div className="flex flex-wrap items-center gap-2 text-slate-500">
                                  {ev.source_authority && (
                                    <span className="capitalize">Authority: {ev.source_authority}</span>
                                  )}
                                  <span>Relevance: {relDisplay}</span>
                                </div>
                              </div>
                              {ev.evidence_text && (
                                <p className="text-slate-600 leading-snug">{ev.evidence_text}</p>
                              )}
                              <div>
                                {hasValidUrl ? (
                                  <a
                                    href={rawUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="text-blue-600 hover:text-blue-700 font-semibold underline"
                                  >
                                    View Source ↗
                                  </a>
                                ) : (
                                  <span className="text-slate-400 italic">
                                    No external URL available
                                  </span>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    ) : (
                      <p className="text-[11px] text-slate-400 italic">
                        No supporting evidence records available.
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* SECTION 4: FINAL DECISION & RANKING */}
      <div className="explain-section decision-section">
        <div className="section-header-row">
          <h5 className="section-heading">Final Recommendation & Decision Basis</h5>
          <RecommendationState status={integration_status} />
        </div>

        <div className="decision-callout-box">
          <strong>Decision Policy Summary:</strong>
          <p>{iDecision?.explanation || getStateExplanationText(integration_status)}</p>
          {iDecision?.decision_basis && <p className="decision-basis-note">Basis: {iDecision.decision_basis}</p>}
        </div>

        <div className="ranking-breakdown-box">
          <div className="rank-calc-row">
            <span>Base Score (0.50 Personalization + 0.50 Trust):</span>
            <span className="font-mono">{(personalization_score * 0.5 + (trust_score / 100) * 0.5).toFixed(4)}</span>
          </div>
          <div className="rank-calc-row">
            <span>Safety Penalty Applied:</span>
            <span className="font-mono penalty-text">-{safety_penalty_applied.toFixed(2)}</span>
          </div>
          <div className="rank-calc-row final-row">
            <span>Final Ranking Score:</span>
            <span className="font-mono final-score-val">{ranking_score.toFixed(4)}</span>
          </div>
        </div>

        <div className="final-rationale-box">
          <strong>Engine Rationale:</strong>
          <p>{ranking_reason}</p>
        </div>
      </div>
    </div>
  );
};

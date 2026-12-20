import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ExplainabilityPanel } from '../ExplainabilityPanel';
import { makeClaimResult, makeEvidence, makeRankedResource } from '../../test/fixtures';
import type { ClaimTrustResult, RankedResource } from '../../types/api';

describe('ExplainabilityPanel', () => {
  it('renders personalization explanation, all 5 core factors, and semantic similarity when available', () => {
    const resource = makeRankedResource({
      personalization_score: 0.875,
      integration_detail: {
        ...makeRankedResource().integration_detail,
        personalization: {
          score: 0.875,
          factors: {
            topic_relevance: 0.95,
            difficulty_fit: 0.82,
            prerequisite_relevance: 0.74,
            time_fit: 1.0,
            preference_match: 0.65,
            semantic_similarity: 0.78,
          },
          explanation: 'Strong fit for Stacks weakness and visual preference.',
        },
      },
    });

    render(<ExplainabilityPanel resource={resource} />);

    expect(screen.getByText('87.50%')).toBeInTheDocument();
    expect(
      screen.getByText('Strong fit for Stacks weakness and visual preference.')
    ).toBeInTheDocument();

    expect(screen.getByText('Topic Relevance')).toBeInTheDocument();
    expect(screen.getByText('95%')).toBeInTheDocument();
    expect(screen.getByText('Difficulty Fit')).toBeInTheDocument();
    expect(screen.getByText('82%')).toBeInTheDocument();
    expect(screen.getByText('Prerequisite Fit')).toBeInTheDocument();
    expect(screen.getByText('74%')).toBeInTheDocument();
    expect(screen.getByText('Time Session Fit')).toBeInTheDocument();
    expect(screen.getByText('Format Preference')).toBeInTheDocument();
    expect(screen.getByText('65%')).toBeInTheDocument();

    expect(screen.getByText('Semantic Similarity')).toBeInTheDocument();
    expect(screen.getByText('78%')).toBeInTheDocument();
  });

  it('omits semantic similarity when not provided by backend', () => {
    const base = makeRankedResource();
    const { semantic_similarity: _omitted, ...fiveFactors } = base.integration_detail.personalization.factors;
    void _omitted;

    const resource = makeRankedResource({
      integration_detail: {
        ...base.integration_detail,
        personalization: {
          ...base.integration_detail.personalization,
          factors: fiveFactors,
        },
      },
    });

    render(<ExplainabilityPanel resource={resource} />);

    expect(screen.getByText('Topic Relevance')).toBeInTheDocument();
    expect(screen.queryByText('Semantic Similarity')).not.toBeInTheDocument();
  });

  it('renders TrustScore summary, evidence coverage, claim-level trust scores, and contradiction penalties cleanly', () => {
    const base = makeRankedResource({
      personalization_score: 0.86,
      trust_score: 22.5,
      integration_status: 'CONTRADICTION_WARNING',
      ranking_score: 0.0,
      safety_penalty_applied: 0.8,
    });

    const claims: ClaimTrustResult[] = [
      makeClaimResult({
        claim: 'A stack removes elements in First-In-First-Out order.',
        predicted_label: 'CONTRADICTED',
        trust_score: 12.4,
        contradiction_penalty: 45.0,
        explanation: 'Directly contradicts LIFO stack definition.',
        evidence: [
          makeEvidence({
            evidence_id: 'EV_CONTRA_1',
            source_name: 'CLRS Textbook',
            source_authority: 'academic',
            relevance_score: 0.96,
            evidence_text: 'Stacks follow Last-In-First-Out (LIFO) ordering.',
            source_url: 'https://mitpress.mit.edu/clrs',
          }),
          makeEvidence({
            evidence_id: 'EV_CONTRA_2',
            source_name: 'NIST DADS',
            source_authority: 'official_repository',
            relevance_score: 0.88,
            evidence_text: 'Only the most recently inserted element can be removed.',
            source_url: 'https://xlinux.nist.gov/dads/HTML/stack.html',
          }),
        ],
      }),
      makeClaimResult({
        claim: 'Push adds an element to the top of the stack.',
        predicted_label: 'SUPPORTED',
        trust_score: 94.2,
        contradiction_penalty: 0.0,
        explanation: 'Verified by multiple authoritative sources.',
        evidence: [
          makeEvidence({
            evidence_id: 'EV_SUPP_1',
            source_name: 'Python Docs',
            source_authority: 'official_docs',
            relevance_score: 0.91,
            evidence_text: 'list.append() adds an item to the top of the stack.',
            source_url: 'https://docs.python.org/3/tutorial/datastructures.html',
          }),
        ],
      }),
    ];

    const resource: RankedResource = {
      ...base,
      integration_detail: {
        ...base.integration_detail,
        trust: {
          score: 22.5,
          status: 'VERY_LOW_TRUST',
          evidence_coverage: 0.67,
          claims_evaluated: 2,
          claim_results: claims,
          explanation: 'Contradiction detected in one of two evaluated claims.',
        },
        integration: {
          status: 'CONTRADICTION_WARNING',
          decision_basis: 'Critical Warning: Contradicted claim detected in PS-2.',
          explanation: 'Contradicted claim triggers safety suppression.',
        },
      },
    };

    render(<ExplainabilityPanel resource={resource} />);

    // Overall Trust & Coverage metrics scoped to their boxes
    expect(screen.getByText('22.5 / 100')).toBeInTheDocument();
    expect(screen.getByText('VERY_LOW_TRUST')).toBeInTheDocument();
    const coverageBox = screen.getByText('Evidence Coverage').parentElement;
    expect(coverageBox).not.toBeNull();
    expect(within(coverageBox as HTMLElement).getByText('67%')).toBeInTheDocument();
    const evaluatedBox = screen.getByText('Claims Evaluated').parentElement;
    expect(evaluatedBox).not.toBeNull();
    expect(within(evaluatedBox as HTMLElement).getByText('2')).toBeInTheDocument();

    // Contradiction Warning Alert Banner
    expect(screen.getByText('Contradiction Warning Detected')).toBeInTheDocument();
    expect(screen.getByText(/severe safety penalty \(-0\.80\)/i)).toBeInTheDocument();

    // Claim-level trust scores & penalties
    expect(screen.getByText('TrustScore: 12.4/100')).toBeInTheDocument();
    expect(screen.getByText('TrustScore: 94.2/100')).toBeInTheDocument();
    expect(screen.getByText(/Contradiction Penalty:\s*-45\.0 pts/)).toBeInTheDocument();
    expect(screen.getByText(/Contradiction Penalty:\s*0\.0 pts/)).toBeInTheDocument();

    // Multiple evidence provenance records rendered on first claim
    expect(screen.getByText('Evidence Provenance (2)')).toBeInTheDocument();
    expect(screen.getByText('EV_CONTRA_1')).toBeInTheDocument();
    expect(screen.getByText('EV_CONTRA_2')).toBeInTheDocument();
    expect(screen.getByText('CLRS Textbook')).toBeInTheDocument();
    expect(screen.getByText('NIST DADS')).toBeInTheDocument();
    expect(screen.getByText('Authority: academic')).toBeInTheDocument();
    expect(screen.getByText('Relevance: 96%')).toBeInTheDocument();

    const links = screen.getAllByRole('link', { name: /View Source/i });
    expect(links).toHaveLength(3);
    expect(links[0]).toHaveAttribute('href', 'https://mitpress.mit.edu/clrs');
    expect(links[0]).toHaveAttribute('target', '_blank');
    expect(links[0]).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('displays empty-evidence message and refuses broken or non-http source URLs', () => {
    const base = makeRankedResource();
    const resource: RankedResource = {
      ...base,
      integration_detail: {
        ...base.integration_detail,
        trust: {
          score: 48.0,
          status: 'LOW_TRUST',
          evidence_coverage: 0.5,
          claims_evaluated: 2,
          claim_results: [
            makeClaimResult({
              claim: 'Unsupported synthetic claim.',
              predicted_label: 'INSUFFICIENT_EVIDENCE',
              trust_score: 20.0,
              contradiction_penalty: 0.0,
              evidence: [],
            }),
            makeClaimResult({
              claim: 'Claim backed by internal corpus row without HTTP URL.',
              predicted_label: 'PARTIALLY_SUPPORTED',
              trust_score: 76.0,
              contradiction_penalty: 0.0,
              evidence: [
                makeEvidence({
                  evidence_id: 'EV_NO_URL',
                  source_name: 'Internal Lecture Notes',
                  source_url: '',
                }),
                makeEvidence({
                  evidence_id: 'EV_BAD_SCHEME',
                  source_name: 'Unsafe Link Row',
                  source_url: 'javascript:alert(1)',
                }),
              ],
            }),
          ],
          explanation: 'Partial evidence coverage across claims.',
        },
      },
    };

    render(<ExplainabilityPanel resource={resource} />);

    expect(screen.getByText('Evidence Provenance (0)')).toBeInTheDocument();
    expect(screen.getByText('No supporting evidence records available.')).toBeInTheDocument();

    expect(screen.getByText('Evidence Provenance (2)')).toBeInTheDocument();
    expect(screen.getByText('EV_NO_URL')).toBeInTheDocument();
    expect(screen.getByText('EV_BAD_SCHEME')).toBeInTheDocument();
    expect(screen.getAllByText('No external URL available')).toHaveLength(2);
    expect(screen.queryByRole('link', { name: /View Source/i })).not.toBeInTheDocument();
  });

  it('remains backward-compatible when legacy responses omit optional evidence fields or semantic_similarity', () => {
    const legacyClaim = {
      claim: 'Legacy verified claim.',
      predicted_label: 'SUPPORTED',
      trust_score: 88.0,
      evidence_support: 0.9,
      evidence_relevance: 0.85,
      source_authority: 0.8,
      verification_consistency: 0.9,
      contradiction_penalty: 0.0,
      explanation: 'Legacy backend payload without evidence provenance array.',
    } as ClaimTrustResult;

    const base = makeRankedResource({
      content_type: null,
      integration_status: 'READY',
    });

    const legacyResource: RankedResource = {
      ...base,
      integration_detail: {
        ...base.integration_detail,
        content_type: null,
        personalization: {
          score: 0.85,
          factors: {
            topic_relevance: 0.9,
            difficulty_fit: 0.8,
            prerequisite_relevance: 0.85,
            time_fit: 0.9,
            preference_match: 0.8,
          },
          explanation: 'Legacy personalization payload.',
        },
        trust: {
          score: 88.0,
          status: 'HIGH_TRUST',
          evidence_coverage: 1.0,
          claims_evaluated: 1,
          claim_results: [legacyClaim],
          explanation: 'Legacy trust payload.',
        },
      },
    };

    const { container } = render(<ExplainabilityPanel resource={legacyResource} />);

    expect(within(container).getByText('"Legacy verified claim."')).toBeInTheDocument();
    expect(within(container).getByText('TrustScore: 88.0/100')).toBeInTheDocument();
    expect(within(container).getByText('Evidence Provenance (0)')).toBeInTheDocument();
    expect(within(container).getByText('No supporting evidence records available.')).toBeInTheDocument();
    expect(within(container).queryByText('Semantic Similarity')).not.toBeInTheDocument();
  });

  it('displays CLAIM_DATA_UNAVAILABLE warning cleanly when claims are unavailable', () => {
    const unavailableResource = makeRankedResource({
      integration_status: 'CLAIM_DATA_UNAVAILABLE',
      trust_score: 0.0,
      safety_penalty_applied: 0.15,
      ranking_score: 0.31,
    });

    render(<ExplainabilityPanel resource={unavailableResource} />);

    expect(screen.getByText(/Reliability Data Unavailable:/i)).toBeInTheDocument();
    expect(screen.queryByText('Claim-Level Verification Audit & Evidence Provenance')).not.toBeInTheDocument();
  });

  it('falls back to built-in policy explanation text when integration explanation is absent', () => {
    const states: Array<{ status: string; expectedPattern: RegExp }> = [
      { status: 'READY', expectedPattern: /Ideal Match: High pedagogical alignment/i },
      { status: 'PERSONALIZED_LOW_TRUST', expectedPattern: /Caution: Good learning fit/i },
      { status: 'TRUSTED_LOW_PERSONALIZATION', expectedPattern: /Reliable content, but it is not a strong fit/i },
      { status: 'LOW_PERSONALIZATION_LOW_TRUST', expectedPattern: /Low learning fit and low reliability\./i },
      { status: 'CONTRADICTION_WARNING', expectedPattern: /Personalization score MUST NOT override reliability warnings\./i },
      { status: 'CLAIM_DATA_UNAVAILABLE', expectedPattern: /Unverified State: Factual claims data is unavailable\./i },
    ];

    for (const tc of states) {
      const base = makeRankedResource({ integration_status: tc.status });
      const minimalResource: RankedResource = {
        ...base,
        integration_detail: {
          ...base.integration_detail,
          integration: {
            status: tc.status,
            decision_basis: '',
            explanation: '',
          },
        },
      };

      const { unmount } = render(<ExplainabilityPanel resource={minimalResource} />);
      expect(screen.getByText(tc.expectedPattern)).toBeInTheDocument();
      unmount();
    }
  });
});

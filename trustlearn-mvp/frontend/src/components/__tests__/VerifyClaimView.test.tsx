import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { VerifyClaimView } from '../VerifyClaimView';
import { makeEvidence, makeVerifyResponse } from '../../test/fixtures';

function mockJsonResponse(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

describe('VerifyClaimView', () => {
  it('renders initial awaiting-verification state without any simulated backend output', () => {
    render(<VerifyClaimView />);

    expect(
      screen.getByRole('heading', { level: 2, name: /TrustLearn Claim & AI Fact Verifier/i })
    ).toBeInTheDocument();
    expect(screen.getByText('AWAITING INPUT')).toBeInTheDocument();
    expect(
      screen.getByText(/Enter an educational claim on the left and click/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Ready • Calls POST \/api\/v1\/verify/i)).toBeInTheDocument();
    expect(screen.queryByText('Reliability Score')).not.toBeInTheDocument();
    expect(screen.queryByText('CLRS Chapter 24')).not.toBeInTheDocument();
    expect(screen.queryByText('TrustLearn Neural Verifier v2')).not.toBeInTheDocument();
  });

  it('validates blank input and does not send a network request', async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, 'fetch');

    render(<VerifyClaimView />);

    const textarea = screen.getByRole('textbox');
    await user.clear(textarea);
    await user.type(textarea, '   ');
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(fetchSpy).not.toHaveBeenCalled();
    expect(screen.getByText('VERIFICATION UNAVAILABLE')).toBeInTheDocument();
    expect(
      screen.getByText('Please enter a claim or AI-generated text to verify.')
    ).toBeInTheDocument();
  });

  it('shows loading state while verification request is pending and resolves cleanly', async () => {
    const user = userEvent.setup();
    let resolveFetch!: (value: Response) => void;
    const pendingPromise = new Promise<Response>((resolve) => {
      resolveFetch = resolve;
    });

    vi.spyOn(globalThis, 'fetch').mockReturnValueOnce(pendingPromise);

    render(<VerifyClaimView />);

    const verifyButton = screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i });
    await user.click(verifyButton);

    expect(screen.getByText('ANALYZING CORPUS...')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Analyzing Claim Against Evidence\.\.\./i })).toBeDisabled();

    resolveFetch(mockJsonResponse(200, makeVerifyResponse()));

    expect(await screen.findByText('TRUSTWORTHY (SUPPORTED)')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i })).toBeEnabled();
  });

  it('submits payload to POST /api/v1/verify and renders supported (trustworthy) response', async () => {
    const user = userEvent.setup();
    const payload = makeVerifyResponse({
      reliability_score: 96.4,
      hallucination_probability: 0.02,
      confidence: 0.92,
      verdict: 'trustworthy',
      flagged_spans: [],
      claims_evaluated: 1,
      issues: [],
      correction_recommendations: [],
      explanation: 'Evaluated 1 claim span(s). All supported by reference corpus.',
    });

    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockJsonResponse(200, payload));

    render(<VerifyClaimView />);

    const domainSelect = screen.getByRole('combobox');
    await user.selectOptions(domainSelect, 'Computer Science - Graph Algorithms');
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledTimes(1);
    });
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toMatch(/\/api\/v1\/verify$/);
    expect(init?.method).toBe('POST');
    expect(JSON.parse(String(init?.body))).toEqual({
      response_text: 'A stack operates on a Last-In-First-Out (LIFO) order.',
      source_context: 'Computer Science - Graph Algorithms',
    });

    expect(await screen.findByText('TRUSTWORTHY (SUPPORTED)')).toBeInTheDocument();
    expect(screen.getByText('96.4 / 100')).toBeInTheDocument();
    expect(screen.getByText('2%')).toBeInTheDocument();
    expect(screen.getByText('92%')).toBeInTheDocument();
    expect(screen.getByText('Claim-Level Analysis & Evidence Provenance (0)')).toBeInTheDocument();
    expect(
      screen.getByText(/No claim details returned \(1 claim evaluated\)\./i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Verified via POST \/api\/v1\/verify/i)).toBeInTheDocument();
  });

  it('submits a revised response and renders before-and-after revision guidance', async () => {
    const user = userEvent.setup();
    const originalPayload = makeVerifyResponse({
      reliability_score: 39.0,
      hallucination_probability: 0.65,
      confidence: 0.7,
      verdict: 'misleading',
      claims_evaluated: 1,
      flagged_spans: [],
      issues: ['Factually contradicted claim detected.'],
      correction_recommendations: ['Correct the stack removal semantics.'],
      explanation: 'Original response contains a contradiction.',
    });
    const revisionPayload = {
      revision_id: 'vrr_test_revision',
      chain_id: 'vrc_test_chain',
      owner_token: 'test-owner-token-32bytes-plus',
      parent_revision_id: null,
      original_response_text: 'A stack operates on a First-In-First-Out (FIFO) order.',
      revised_response_text: 'A stack operates on a Last-In-First-Out (LIFO) order.',
      source_context: 'Computer Science - Data Structures',
      original_verification: originalPayload,
      revised_verification: makeVerifyResponse({
        reliability_score: 98.5,
        hallucination_probability: 0.02,
        confidence: 0.95,
        verdict: 'trustworthy',
        claims_evaluated: 1,
        flagged_spans: [],
        issues: [],
        correction_recommendations: [],
        explanation: 'Revised response is supported.',
      }),
      comparison: {
        trust_score_delta: 59.5,
        verdict_changed: true,
        original_verdict: 'misleading',
        revised_verdict: 'trustworthy',
        flagged_claim_count_before: 1,
        flagged_claim_count_after: 0,
        unresolved_issue_count_before: 1,
        unresolved_issue_count_after: 0,
        evidence_coverage_delta: 100,
        factual_correctness_delta: 100,
        improved: true,
        guidance: ['TrustScore improved.', 'No unresolved claim spans remain in the revised response.'],
      },
      created_at: '2026-12-20T14:00:00+00:00',
    };

    vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockJsonResponse(200, originalPayload))
      .mockResolvedValueOnce(mockJsonResponse(200, revisionPayload))
      .mockResolvedValueOnce(mockJsonResponse(200, {
        chain_id: 'vrc_test_chain',
        deleted: true,
        revision_count: 1,
      }));

    render(<VerifyClaimView />);

    await user.clear(screen.getAllByRole('textbox')[0]);
    await user.type(screen.getAllByRole('textbox')[0], 'A stack operates on a First-In-First-Out (FIFO) order.');
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));
    await waitFor(() => {
      expect(screen.getByText(/MISLEADING/i)).toBeInTheDocument();
    });

    const revisionInput = screen.getByRole('textbox', { name: 'Revised response' });
    await user.clear(revisionInput);
    await user.type(revisionInput, 'A stack operates on a Last-In-First-Out (LIFO) order.');
    await user.click(screen.getByRole('button', { name: /Submit Revised Response/i }));

    expect(await screen.findByText(/Revision vrr_test_revision/i)).toBeInTheDocument();
    expect(screen.getByText('+59.5')).toBeInTheDocument();
    expect(screen.getAllByText('trustworthy').length).toBeGreaterThan(0);
    expect(screen.getByText(/No unresolved claim spans remain/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Delete Entire Revision Chain/i }));
    await waitFor(() => {
      expect(screen.queryByText(/Revision vrr_test_revision/i)).not.toBeInTheDocument();
    });
    expect(window.localStorage.length).toBe(0);
  });

  it('clears stale revision comparison and displays authorization failure', async () => {
    const user = userEvent.setup();
    const originalPayload = makeVerifyResponse({
      reliability_score: 39.0,
      verdict: 'misleading',
      flagged_spans: [],
      issues: ['Contradiction'],
      correction_recommendations: ['Correct the assertion'],
      explanation: 'Original contradiction',
    });

    vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockJsonResponse(200, originalPayload))
      .mockResolvedValueOnce(mockJsonResponse(403, {
        detail: 'Revision owner capability is missing or invalid.',
      }));

    render(<VerifyClaimView />);
    await user.clear(screen.getAllByRole('textbox')[0]);
    await user.type(screen.getAllByRole('textbox')[0], 'A stack follows FIFO order.');
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    const revisionInput = await screen.findByRole('textbox', { name: 'Revised response' });
    await user.clear(revisionInput);
    await user.type(revisionInput, 'A stack follows LIFO order.');
    await user.click(screen.getByRole('button', { name: /Submit Revised Response/i }));

    expect(await screen.findByText(/Revision owner capability is missing or invalid/i)).toBeInTheDocument();
    expect(screen.queryByText(/TrustScore Change/i)).not.toBeInTheDocument();
  });

  it('renders unresolved revision results and remaining guidance', async () => {
    const user = userEvent.setup();
    const originalPayload = makeVerifyResponse({
      verdict: 'misleading',
      reliability_score: 39,
      flagged_spans: [],
      issues: ['Contradiction'],
      correction_recommendations: ['Correct the assertion'],
      explanation: 'Original contradiction',
    });
    const unresolvedRevision = {
      revision_id: 'vrr_unresolved',
      chain_id: 'vrc_unresolved',
      owner_token: 'test-owner-token',
      expires_at: '2026-12-21T00:00:00+00:00',
      parent_revision_id: null,
      original_response_text: 'A stack follows FIFO order.',
      revised_response_text: 'A stack follows FIFO in the queue and LIFO in the stack.',
      original_verification: originalPayload,
      revised_verification: makeVerifyResponse({
        verdict: 'misleading',
        reliability_score: 42,
        flagged_spans: [],
        issues: ['Unresolved claim remains.'],
        correction_recommendations: ['Add a supported queue-versus-stack scope clarification.'],
        explanation: 'Revision still has unresolved scope.',
      }),
      comparison: {
        trust_score_delta: 3,
        verdict_changed: false,
        original_verdict: 'misleading',
        revised_verdict: 'misleading',
        flagged_claim_count_before: 1,
        flagged_claim_count_after: 1,
        unresolved_issue_count_before: 1,
        unresolved_issue_count_after: 1,
        evidence_coverage_delta: 0,
        factual_correctness_delta: 0,
        improved: false,
        guidance: ['Unresolved claims remain: A stack follows FIFO in the queue and LIFO in the stack.'],
      },
      created_at: '2026-12-20T14:00:00+00:00',
    };

    vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockJsonResponse(200, originalPayload))
      .mockResolvedValueOnce(mockJsonResponse(200, unresolvedRevision));

    render(<VerifyClaimView />);
    await user.clear(screen.getAllByRole('textbox')[0]);
    await user.type(screen.getAllByRole('textbox')[0], 'A stack follows FIFO order.');
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    const revisionInput = await screen.findByRole('textbox', { name: 'Revised response' });
    await user.clear(revisionInput);
    await user.type(revisionInput, 'A stack follows FIFO in the queue and LIFO in the stack.');
    await user.click(screen.getByRole('button', { name: /Submit Revised Response/i }));

    expect(await screen.findByText(/Unresolved claims remain/i)).toBeInTheDocument();
    expect(screen.getByText(/Remaining correction guidance/i)).toBeInTheDocument();
  });

  it('renders contradicted (fabricated) response with flagged spans, issues, corrections, and evidence links', async () => {
    const user = userEvent.setup();
    const contradictedPayload = makeVerifyResponse({
      reliability_score: 18.5,
      hallucination_probability: 0.85,
      confidence: 0.89,
      verdict: 'fabricated',
      claims_evaluated: 1,
      explanation: "Verdict: 'fabricated'. Found 1 contradicted claim(s).",
      flagged_spans: [
        {
          text: 'A stack removes elements in First-In-First-Out order.',
          start: 0,
          end: 53,
          label: 'CONTRADICTED',
          reason: 'Claim is contradicted by ground-truth reference evidence from Wikipedia.',
          explanation: 'Reference defines stack removal as Last-In-First-Out (LIFO).',
          evidence: [
            makeEvidence({
              evidence_id: 'EV_STACK_01',
              source_name: 'Wikipedia',
              source_authority: 'encyclopedia',
              relevance_score: 0.95,
              evidence_text: 'Stacks remove the most recently added element first (LIFO).',
              source_url: 'https://en.wikipedia.org/wiki/Stack_(abstract_data_type)',
            }),
            makeEvidence({
              evidence_id: 'EV_STACK_02',
              source_name: 'Course Notes (Internal)',
              source_authority: 'course_textbook',
              relevance_score: 0.8,
              evidence_text: 'LIFO ordering governs pop operations.',
              source_url: '',
            }),
          ],
        },
      ],
      issues: [
        "Factually contradicted claim detected: 'A stack removes elements in First-In-First-Out order.'",
      ],
      correction_recommendations: [
        'Revise statement to reflect Last-In-First-Out (LIFO) removal semantics for stacks.',
      ],
    });

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockJsonResponse(200, contradictedPayload)
    );

    render(<VerifyClaimView />);

    await user.click(screen.getByRole('button', { name: /Contradicted Claim/i }));
    expect(screen.getByRole('textbox')).toHaveValue(
      'Binary search runs in O(log n) time and works on unsorted arrays without preprocessing.'
    );
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('FABRICATED (CONTRADICTION DETECTED)')).toBeInTheDocument();
    expect(screen.getByText('18.5 / 100')).toBeInTheDocument();
    expect(screen.getByText('85%')).toBeInTheDocument();
    expect(screen.getByText('Claim-Level Analysis & Evidence Provenance (1)')).toBeInTheDocument();
    expect(screen.getByText('"A stack removes elements in First-In-First-Out order."')).toBeInTheDocument();
    expect(screen.getByText('CONTRADICTED')).toBeInTheDocument();

    expect(screen.getByText('Identified Issues')).toBeInTheDocument();
    expect(screen.getByText(/Factually contradicted claim detected/i)).toBeInTheDocument();
    expect(screen.getByText('Correction Recommendations')).toBeInTheDocument();
    expect(
      screen.getByText('Revise statement to reflect Last-In-First-Out (LIFO) removal semantics for stacks.')
    ).toBeInTheDocument();

    expect(screen.getByText('EV_STACK_01')).toBeInTheDocument();
    expect(screen.getByText('EV_STACK_02')).toBeInTheDocument();
    const validLinks = screen.getAllByRole('link', { name: /View Source/i });
    expect(validLinks).toHaveLength(1);
    expect(validLinks[0]).toHaveAttribute(
      'href',
      'https://en.wikipedia.org/wiki/Stack_(abstract_data_type)'
    );
    expect(validLinks[0]).toHaveAttribute('target', '_blank');
    expect(validLinks[0]).toHaveAttribute('rel', 'noopener noreferrer');
    expect(screen.getByText('No external URL available')).toBeInTheDocument();
  });

  it('renders partially_reliable response cleanly with partial-support span details', async () => {
    const user = userEvent.setup();
    const partialPayload = makeVerifyResponse({
      reliability_score: 68.0,
      hallucination_probability: 0.15,
      confidence: 0.72,
      verdict: 'partially_reliable',
      claims_evaluated: 1,
      explanation: "Verdict: 'partially_reliable'. Partial scope support detected.",
      flagged_spans: [
        {
          text: 'Binary search always runs in O(log n) even on unsorted linked lists.',
          start: 0,
          end: 69,
          label: 'PARTIALLY_SUPPORTED',
          reason: 'Claim has partial support from Wikipedia but contains unverified scope constraints.',
          explanation: 'O(log n) applies to sorted random-access arrays.',
          evidence: [makeEvidence({ evidence_id: 'EV_BS_01', source_name: 'Wikipedia' })],
        },
      ],
      issues: ['Partially supported claim with unverified constraints.'],
      correction_recommendations: ['Clarify that O(log n) binary search requires a sorted array.'],
    });

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockJsonResponse(200, partialPayload)
    );

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('PARTIALLY RELIABLE')).toBeInTheDocument();
    expect(screen.getByText('68.0 / 100')).toBeInTheDocument();
    expect(screen.getByText('15%')).toBeInTheDocument();
    expect(screen.getByText('PARTIALLY_SUPPORTED')).toBeInTheDocument();
    expect(
      screen.getByText('Clarify that O(log n) binary search requires a sorted array.')
    ).toBeInTheDocument();
  });

  it('renders unverifiable (insufficient evidence) response cleanly when evidence corpus returns no matches', async () => {
    const user = userEvent.setup();
    const unverifiablePayload = makeVerifyResponse({
      reliability_score: 30.0,
      hallucination_probability: 0.35,
      confidence: 0.25,
      verdict: 'unverifiable',
      claims_evaluated: 1,
      explanation: "Verdict: 'unverifiable'. No corroborating evidence found.",
      flagged_spans: [
        {
          text: 'Quantum arrays sort in constant sub-nanosecond time.',
          start: 0,
          end: 52,
          label: 'INSUFFICIENT_EVIDENCE',
          reason: 'No relevant supporting evidence found in the reference corpus.',
          explanation: 'No matching reference records exceeded relevance threshold.',
          evidence: [],
        },
      ],
      issues: ["Unverifiable assertion lacking supporting evidence: 'Quantum arrays sort in constant sub-nanosecond time.'"],
      correction_recommendations: ['Add a trusted reference source or qualify this statement.'],
    });

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockJsonResponse(200, unverifiablePayload)
    );

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('UNVERIFIABLE (INSUFFICIENT EVIDENCE)')).toBeInTheDocument();
    expect(screen.getByText('INSUFFICIENT_EVIDENCE')).toBeInTheDocument();
    expect(
      screen.getByText('No matching evidence records retrieved for this span.')
    ).toBeInTheDocument();
  });

  it('displays API error state on server failure and never renders simulated verification results', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockJsonResponse(503, { detail: 'Verification corpus service unavailable' })
    );

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('VERIFICATION UNAVAILABLE')).toBeInTheDocument();
    expect(screen.getByText('Verification corpus service unavailable')).toBeInTheDocument();

    expect(screen.queryByText('Reliability Score')).not.toBeInTheDocument();
    expect(screen.queryByText('TRUSTWORTHY (SUPPORTED)')).not.toBeInTheDocument();
    expect(screen.queryByText('CLRS Chapter 24')).not.toBeInTheDocument();
    expect(screen.queryByText('TrustLearn Neural Verifier v2')).not.toBeInTheDocument();
  });

  it('displays offline state cleanly on network rejection without fabricated fallback metrics', async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new TypeError('Failed to fetch'));

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('VERIFICATION UNAVAILABLE')).toBeInTheDocument();
    expect(screen.getByText('Failed to connect to PS-2 Verification Engine.')).toBeInTheDocument();

    expect(screen.queryByText('Reliability Score')).not.toBeInTheDocument();
    expect(screen.queryByText('Flagged Spans (0)')).not.toBeInTheDocument();
    expect(screen.queryByText('CLRS Chapter 24')).not.toBeInTheDocument();
  });

  it('renders misleading verdict and rejects non-http evidence URLs in flagged spans', async () => {
    const user = userEvent.setup();
    const misleadingPayload = makeVerifyResponse({
      reliability_score: 42.0,
      hallucination_probability: 0.62,
      confidence: 0.7,
      verdict: 'misleading',
      claims_evaluated: 1,
      explanation: "Verdict: 'misleading'. Low factual reliability detected.",
      flagged_spans: [
        {
          text: 'Stacks guarantee O(1) arbitrary search by index.',
          start: 0,
          end: 49,
          label: 'CONTRADICTED',
          reason: 'Claim conflicts with stack sequential access rules.',
          explanation: 'Stacks only allow O(1) push/pop at the top.',
          evidence: [
            makeEvidence({
              evidence_id: 'EV_JS_BAD',
              source_name: 'Legacy Entry',
              source_url: 'javascript:void(0)',
            }),
          ],
        },
      ],
      issues: ['Contradicted runtime claim.'],
      correction_recommendations: ['Specify LIFO top-only O(1) operations.'],
    });

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockJsonResponse(200, misleadingPayload)
    );

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('MISLEADING (LOW RELIABILITY)')).toBeInTheDocument();
    expect(screen.getByText('42.0 / 100')).toBeInTheDocument();
    expect(screen.getByText('No external URL available')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /View Source/i })).not.toBeInTheDocument();
  });

  it('renders supporting evidence provenance from claim_details for SUPPORTED claims', async () => {
    const user = userEvent.setup();
    const supportedWithDetails = makeVerifyResponse({
      verdict: 'trustworthy',
      reliability_score: 94.0,
      hallucination_probability: 0.04,
      confidence: 0.9,
      flagged_spans: [],
      claim_details: [
        {
          text: 'A stack operates on a Last-In-First-Out (LIFO) order.',
          start: 0,
          end: 53,
          label: 'SUPPORTED',
          explanation: 'Supported by reference evidence.',
          evidence: [
            makeEvidence({
              evidence_id: 'EVD_STACK_01',
              source_name: 'NIST DADS',
              source_authority: 'high',
              relevance_score: 0.96,
              evidence_text: 'A stack is a LIFO data structure.',
              source_url: 'https://xlinux.nist.gov/dads/HTML/stack.html',
            }),
          ],
        },
      ],
    });

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      mockJsonResponse(200, supportedWithDetails)
    );

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('TRUSTWORTHY (SUPPORTED)')).toBeInTheDocument();
    expect(screen.getByText('SUPPORTED')).toBeInTheDocument();
    expect(screen.getByText('EVD_STACK_01')).toBeInTheDocument();
    expect(screen.getByText('NIST DADS')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /View Source/i })).toHaveAttribute(
      'href',
      'https://xlinux.nist.gov/dads/HTML/stack.html'
    );
  });

  it('uploads a document in Document mode and displays page/section provenance', async () => {
    const user = userEvent.setup();
    const docPayload = makeVerifyResponse({
      verdict: 'trustworthy',
      reliability_score: 95.0,
      filename: 'notes.txt',
      file_type: 'txt',
      segment_count: 1,
      extracted_characters: 52,
      claim_details: [
        {
          text: 'A stack operates on a Last-In-First-Out (LIFO) order.',
          start: 0,
          end: 53,
          label: 'SUPPORTED',
          location: 'Section 1',
          explanation: 'Supported by reference evidence.',
          evidence: [makeEvidence({ evidence_id: 'EVD_001', source_name: 'NIST DADS' })],
        },
      ],
    });

    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockJsonResponse(200, docPayload));

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Document \(PDF\/DOCX\/TXT\)/i }));
    const fileInput = screen.getByLabelText(/Upload Educational Document/i);
    const file = new File(['A stack operates on a Last-In-First-Out (LIFO) order.'], 'notes.txt', {
      type: 'text/plain',
    });
    await user.upload(fileInput, file);
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('TRUSTWORTHY (SUPPORTED)')).toBeInTheDocument();
    expect(screen.getAllByText('notes.txt').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Section 1')).toBeInTheDocument();
    expect(String(fetchSpy.mock.calls[0][0])).toMatch(/\/api\/v1\/verify\/document$/);
  });

  it('submits an external educational URL in URL mode and renders verified result', async () => {
    const user = userEvent.setup();
    const urlPayload = makeVerifyResponse({
      verdict: 'trustworthy',
      reliability_score: 93.0,
      fetched_url: 'https://example.edu/stacks',
      page_title: 'Stacks Reference',
      extracted_characters: 120,
      claim_details: [
        {
          text: 'A stack operates on a Last-In-First-Out (LIFO) order.',
          start: 0,
          end: 53,
          label: 'SUPPORTED',
          location: 'https://example.edu/stacks',
          explanation: 'Supported by reference evidence.',
          evidence: [makeEvidence({ evidence_id: 'EVD_002', source_name: 'NIST DADS' })],
        },
      ],
    });

    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(mockJsonResponse(200, urlPayload));

    render(<VerifyClaimView />);
    await user.click(screen.getByRole('button', { name: /Educational URL/i }));
    await user.type(
      screen.getByLabelText(/Public Educational URL/i),
      'https://example.edu/stacks'
    );
    await user.click(screen.getByRole('button', { name: /Verify Claim & Analyze Risk/i }));

    expect(await screen.findByText('TRUSTWORTHY (SUPPORTED)')).toBeInTheDocument();
    expect(screen.getByText('Stacks Reference')).toBeInTheDocument();
    expect(String(fetchSpy.mock.calls[0][0])).toMatch(/\/api\/v1\/verify\/url$/);
  });
});

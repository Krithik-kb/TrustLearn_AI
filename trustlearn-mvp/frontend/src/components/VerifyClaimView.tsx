import React, { useState } from 'react';
import {
  deleteVerificationRevisionChainV1,
  submitVerificationRevisionV1,
  verifyClaimV1,
  verifyDocumentV1,
  verifyUrlV1,
} from '../services/api';
import type {
  ClaimDetailV1,
  VerificationRevisionResponseV1,
  VerifyResponseV1,
} from '../types/api';

type VerifyInputMode = 'text' | 'document' | 'url';

export const VerifyClaimView: React.FC = () => {
  const [inputMode, setInputMode] = useState<VerifyInputMode>('text');
  const [claimText, setClaimText] = useState<string>(
    'A stack operates on a Last-In-First-Out (LIFO) order.'
  );
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [targetUrl, setTargetUrl] = useState<string>('');
  const [domain, setDomain] = useState<string>('Computer Science - Data Structures');
  const [loading, setLoading] = useState<boolean>(false);
  const [latency, setLatency] = useState<number | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [verificationResult, setVerificationResult] = useState<VerifyResponseV1 | null>(null);
  const [originalVerifiedText, setOriginalVerifiedText] = useState<string>('');
  const [revisionText, setRevisionText] = useState<string>('');
  const [revisionLoading, setRevisionLoading] = useState<boolean>(false);
  const [revisionError, setRevisionError] = useState<string | null>(null);
  const [revisionResult, setRevisionResult] = useState<VerificationRevisionResponseV1 | null>(null);
  const [revisionOwnerToken, setRevisionOwnerToken] = useState<string | null>(null);
  const [deletionLoading, setDeletionLoading] = useState<boolean>(false);

  const handleVerify = async () => {
    if (inputMode === 'text' && !claimText.trim()) {
      setErrorMessage('Please enter a claim or AI-generated text to verify.');
      setVerificationResult(null);
      return;
    }
    if (inputMode === 'document' && !selectedFile) {
      setErrorMessage('Please choose a PDF, DOCX, or TXT file to verify.');
      setVerificationResult(null);
      return;
    }
    if (inputMode === 'url' && !targetUrl.trim()) {
      setErrorMessage('Please enter an educational HTTP/HTTPS URL to verify.');
      setVerificationResult(null);
      return;
    }
    setLoading(true);
    setErrorMessage(null);
    const start = performance.now();
    try {
      const res =
        inputMode === 'document' && selectedFile
          ? await verifyDocumentV1(selectedFile, domain)
          : inputMode === 'url'
            ? await verifyUrlV1({ url: targetUrl.trim(), source_context: domain })
            : await verifyClaimV1({
                response_text: claimText,
                source_context: domain,
              });
      setLatency(Math.round(performance.now() - start));
      setVerificationResult(res);
      setRevisionResult(null);
      setRevisionError(null);
      setRevisionOwnerToken(null);
      if (inputMode === 'text') {
        setOriginalVerifiedText(claimText.trim());
        setRevisionText(claimText.trim());
      } else {
        setOriginalVerifiedText('');
        setRevisionText('');
      }
    } catch (err: unknown) {
      setLatency(null);
      setVerificationResult(null);
      setErrorMessage(
        err instanceof Error
          ? err.message
          : 'Verification backend is offline or unreachable.'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleRevision = async () => {
    if (!originalVerifiedText.trim()) {
      setRevisionError('Revision comparison is available for text claims. Verify the original text again first.');
      return;
    }
    if (!revisionText.trim()) {
      setRevisionError('Enter a revised response before re-verification.');
      return;
    }
    if (revisionText.trim() === originalVerifiedText.trim()) {
      setRevisionError('The revised response is unchanged from the original response.');
      return;
    }

    setRevisionLoading(true);
    setRevisionError(null);
    setRevisionResult(null);
    try {
      const res = await submitVerificationRevisionV1({
        original_response_text: originalVerifiedText,
        revised_response_text: revisionText.trim(),
        source_context: domain,
        chain_id: revisionResult?.chain_id,
        parent_revision_id: revisionResult?.revision_id,
      }, revisionOwnerToken || undefined);
      if (res.owner_token) {
        setRevisionOwnerToken(res.owner_token);
      }
      setRevisionResult(res);
    } catch (err: unknown) {
      setRevisionError(
        err instanceof Error
          ? err.message
          : 'Revision verification could not be completed.'
      );
    } finally {
      setRevisionLoading(false);
    }
  };

  const handleRevisionDeletion = async () => {
    if (!revisionResult || !revisionOwnerToken) {
      setRevisionError('No owner capability is available for this revision chain.');
      return;
    }
    setDeletionLoading(true);
    setRevisionError(null);
    try {
      await deleteVerificationRevisionChainV1(
        revisionResult.chain_id,
        revisionOwnerToken
      );
      setRevisionResult(null);
      setRevisionOwnerToken(null);
      setRevisionError(null);
    } catch (err: unknown) {
      setRevisionError(
        err instanceof Error
          ? err.message
          : 'Revision chain deletion could not be completed.'
      );
    } finally {
      setDeletionLoading(false);
    }
  };

  const verdict = verificationResult?.verdict || '';
  const isTrustworthy = verdict === 'trustworthy';
  const isPartiallyReliable = verdict === 'partially_reliable';
  const isProblematic = verdict === 'misleading' || verdict === 'fabricated';

  const getVerdictLabel = (v: string) => {
    switch (v) {
      case 'trustworthy':
        return 'TRUSTWORTHY (SUPPORTED)';
      case 'partially_reliable':
        return 'PARTIALLY RELIABLE';
      case 'misleading':
        return 'MISLEADING (LOW RELIABILITY)';
      case 'fabricated':
        return 'FABRICATED (CONTRADICTION DETECTED)';
      case 'unverifiable':
        return 'UNVERIFIABLE (INSUFFICIENT EVIDENCE)';
      default:
        return v ? v.toUpperCase() : 'AWAITING VERIFICATION';
    }
  };

  // Prefer full claim_details (includes SUPPORTED provenance); fallback to flagged_spans for older payloads
  const displayClaims: Array<ClaimDetailV1 & { reason?: string }> =
    verificationResult?.claim_details && verificationResult.claim_details.length > 0
      ? verificationResult.claim_details
      : (verificationResult?.flagged_spans || []).map((s) => ({
          text: s.text,
          start: s.start,
          end: s.end,
          label: s.label,
          explanation: s.explanation,
          reason: s.reason,
          evidence: s.evidence,
        }));

  return (
    <div
      className="tab-page p-gutter-md lg:p-gutter-lg max-w-[1440px] w-full mx-auto flex flex-col gap-gutter-lg"
      id="tab-verify"
    >
      {/* Header & 3D Shield Placeholder */}
      <section className="bg-light-surface rounded-xl border border-light-outline-variant p-gutter-lg shadow-sm grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-center">
        <div className="lg:col-span-9 flex flex-col gap-2">
          <span className="self-start px-3 py-1 rounded-full bg-status-teal-container text-on-status-teal-container font-label text-label-md">
            Evidence-First Claim Verification
          </span>
          <h2 className="font-display text-display-lg-mobile md:text-display-lg text-light-on-surface">
            TrustLearn Claim &amp; AI Fact Verifier
          </h2>
          <p className="font-body text-body-lg text-light-on-surface-variant max-w-prose">
            Detect hallucinations, inspect claim-level evidence provenance (including supporting citations), and check factual consistency against the reference corpus.
          </p>
        </div>

        {/* Dedicated 3D Asset Placeholder 3: Verification Shield */}
        <div className="lg:col-span-3 flex justify-center">
          <div
            data-3d-slot="verify-claim-shield"
            data-asset-type="glb-gltf-or-png"
            className="w-full max-w-[210px] h-36 rounded-xl bg-light-surface-container border border-light-outline-variant flex flex-col items-center justify-center p-3"
          >
            <svg viewBox="0 0 120 100" className="w-28 h-24" aria-label="3D Verification Shield Placeholder">
              <path
                d="M60 12 L94 26 V52 C94 72 78 86 60 92 C42 86 26 72 26 52 V26 L60 12 Z"
                fill="#D2E4FF"
                stroke="#1B558B"
                strokeWidth="2.5"
              />
              <path
                d="M46 52 L56 62 L76 40"
                fill="none"
                stroke="#0F766E"
                strokeWidth="4"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span className="font-mono text-label-sm text-light-outline">3D Trust Shield · GLB Ready</span>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg">
        {/* Input Form Area */}
        <div className="lg:col-span-5 bg-light-surface p-gutter-lg rounded-lg border border-light-outline-variant shadow-sm space-y-4">
          <div className="flex flex-wrap gap-1.5 p-1 bg-light-surface-container-low rounded-lg border border-light-outline-variant">
            {([
              { id: 'text', label: 'Text Claim' },
              { id: 'document', label: 'Document (PDF/DOCX/TXT)' },
              { id: 'url', label: 'Educational URL' },
            ] as const).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setInputMode(tab.id);
                  setErrorMessage(null);
                }}
                className={`flex-1 px-2.5 py-1.5 rounded-md text-xs font-bold transition-colors cursor-pointer ${
                  inputMode === tab.id
                    ? 'bg-light-primary text-light-on-primary shadow-sm'
                    : 'text-light-on-surface-variant hover:text-light-primary'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {inputMode === 'text' && (
            <div>
              <label className="block text-xs font-bold uppercase text-light-on-surface-variant mb-1.5">
                Educational Claim or AI Text to Verify
              </label>
              <textarea
                id="claim-input"
                rows={5}
                value={claimText}
                onChange={(e) => setClaimText(e.target.value)}
                placeholder="e.g. A stack operates on a Last-In-First-Out (LIFO) order."
                className="w-full text-sm p-3.5 border border-light-outline-variant bg-light-surface-container-low rounded-md focus:ring-2 focus:ring-light-primary/20 focus:border-light-primary"
              />
            </div>
          )}

          {inputMode === 'document' && (
            <div className="space-y-2">
              <label
                htmlFor="document-upload-input"
                className="block text-xs font-bold uppercase text-light-on-surface-variant"
              >
                Upload Educational Document (.pdf, .docx, .txt, max 5 MB)
              </label>
              <input
                id="document-upload-input"
                type="file"
                accept=".pdf,.docx,.txt,application/pdf,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="w-full text-xs p-3 border border-dashed border-light-outline-variant bg-light-surface-container-low rounded-md file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-bold file:bg-light-primary file:text-light-on-primary cursor-pointer"
              />
              {selectedFile && (
                <p className="text-xs text-light-on-surface-variant">
                  Selected: <strong>{selectedFile.name}</strong> ({Math.max(1, Math.round(selectedFile.size / 1024))} KB)
                </p>
              )}
            </div>
          )}

          {inputMode === 'url' && (
            <div className="space-y-2">
              <label
                htmlFor="url-verify-input"
                className="block text-xs font-bold uppercase text-light-on-surface-variant"
              >
                Public Educational URL (HTTP / HTTPS)
              </label>
              <input
                id="url-verify-input"
                type="url"
                value={targetUrl}
                onChange={(e) => setTargetUrl(e.target.value)}
                placeholder="https://docs.python.org/3/tutorial/datastructures.html"
                className="w-full text-sm p-3 border border-light-outline-variant bg-light-surface-container-low rounded-md focus:ring-2 focus:ring-light-primary/20 focus:border-light-primary"
              />
              <p className="text-[11px] text-light-outline">
                Localhost, private IPs, and non-HTTP schemes are blocked for SSRF safety.
              </p>
            </div>
          )}

          <div>
            <label className="block text-xs font-bold uppercase text-light-on-surface-variant mb-1.5">
              Subject Context Domain
            </label>
            <select
              id="claim-domain"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              className="w-full text-sm p-2.5 border border-light-outline-variant rounded-md bg-light-surface focus:ring-2 focus:ring-light-primary/20 focus:border-light-primary"
            >
              <option value="Computer Science - Data Structures">Computer Science - Data Structures</option>
              <option value="Computer Science - Algorithms">Computer Science - Algorithms</option>
              <option value="Computer Science - Graph Algorithms">Computer Science - Graph Algorithms</option>
              <option value="Mathematics - Discrete Math">Mathematics - Discrete Math</option>
              <option value="General Science">General Science</option>
            </select>
          </div>

          {inputMode === 'text' && (
            <div className="flex flex-wrap gap-2 pt-1">
              <button
                type="button"
                onClick={() => setClaimText('A stack operates on a Last-In-First-Out (LIFO) order.')}
                className="px-3 py-1.5 bg-status-green-container text-on-status-green-container rounded-md text-xs font-semibold cursor-pointer"
              >
                Supported Claim
              </button>
              <button
                type="button"
                onClick={() =>
                  setClaimText('Binary search runs in O(log n) time and works on unsorted arrays without preprocessing.')
                }
                className="px-3 py-1.5 bg-light-error-container text-light-on-error-container rounded-md text-xs font-semibold cursor-pointer"
              >
                Contradicted Claim
              </button>
              <button
                type="button"
                onClick={() => setClaimText('Quantum entanglement accelerates magnetic tape backup speeds.')}
                className="px-3 py-1.5 bg-status-purple-container text-on-status-purple-container rounded-md text-xs font-semibold cursor-pointer"
              >
                Unverifiable Claim
              </button>
            </div>
          )}

          <button
            id="verify-btn"
            type="button"
            onClick={handleVerify}
            disabled={loading}
            className="w-full py-3 bg-light-primary hover:bg-light-primary-container disabled:opacity-50 text-light-on-primary font-bold rounded-md shadow-sm transition-all flex items-center justify-center gap-2 cursor-pointer"
          >
            {loading ? 'Analyzing Claim Against Evidence...' : 'Verify Claim & Analyze Risk'}
          </button>

          {errorMessage && (
            <div className="p-3 bg-light-error-container border border-light-error rounded-md text-xs text-light-on-error-container font-medium">
              {errorMessage}
            </div>
          )}
        </div>

        {/* Verification Results Area */}
        <div className="lg:col-span-7 bg-light-surface p-gutter-lg rounded-lg border border-light-outline-variant shadow-sm flex flex-col justify-between space-y-4">
          <div className="space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-light-outline-variant">
              <h3 className="font-headline text-headline-md text-light-on-surface">
                Verification Result &amp; TrustScore
              </h3>
              <span
                id="verdict-badge"
                className={`px-3 py-1 rounded-full text-xs font-bold ${
                  !verificationResult
                    ? 'bg-light-surface-variant text-light-on-surface-variant'
                    : isTrustworthy
                    ? 'bg-status-green-container text-on-status-green-container'
                    : isPartiallyReliable
                    ? 'bg-status-orange-container text-on-status-orange-container'
                    : isProblematic
                    ? 'bg-light-error-container text-light-on-error-container'
                    : 'bg-status-purple-container text-on-status-purple-container'
                }`}
              >
                {verificationResult
                  ? getVerdictLabel(verdict)
                  : loading
                  ? 'ANALYZING CORPUS...'
                  : errorMessage
                  ? 'VERIFICATION UNAVAILABLE'
                  : 'AWAITING INPUT'}
              </span>
            </div>

            {!verificationResult ? (
              <div className="py-12 text-center text-light-outline text-sm">
                Enter an educational claim on the left and click &quot;Verify Claim &amp; Analyze Risk&quot; to inspect retrieved evidence provenance.
              </div>
            ) : (
              <>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  <div className="p-3 bg-light-surface-container rounded-md border border-light-outline-variant text-center">
                    <span className="text-[11px] font-semibold text-light-outline block">TrustScore</span>
                    <span
                      id="verdict-score"
                      className={`text-xl font-black font-mono ${
                        isTrustworthy ? 'text-status-green' : isProblematic ? 'text-light-error' : 'text-light-on-surface'
                      }`}
                    >
                      {verificationResult.reliability_score.toFixed(1)} / 100
                    </span>
                  </div>
                  <div className="p-3 bg-light-surface-container-low rounded-md border border-light-outline-variant text-center">
                    <span className="text-[11px] font-semibold text-light-outline block">Hallucination Risk</span>
                    <span
                      id="verdict-risk"
                      className={`text-xl font-black font-mono ${
                        isTrustworthy ? 'text-status-green' : isProblematic ? 'text-light-error' : 'text-light-on-surface'
                      }`}
                    >
                      {Math.round(verificationResult.hallucination_probability * 100)}%
                    </span>
                  </div>
                  <div className="p-3 bg-light-surface-container-low rounded-md border border-light-outline-variant text-center">
                    <span className="text-[11px] font-semibold text-light-outline block">Confidence</span>
                    <span className="text-xl font-black font-mono text-light-primary">
                      {Math.round(verificationResult.confidence * 100)}%
                    </span>
                  </div>
                </div>

                {(verificationResult.filename || verificationResult.fetched_url) && (
                  <div className="p-2.5 rounded-md bg-light-surface-container text-xs text-light-on-surface flex flex-wrap items-center gap-2 border border-light-outline-variant">
                    {verificationResult.filename && (
                      <span>
                        Document: <strong>{verificationResult.filename}</strong> (
                        {verificationResult.file_type?.toUpperCase()},{' '}
                        {verificationResult.segment_count ?? 1} segment(s))
                      </span>
                    )}
                    {verificationResult.fetched_url && (
                      <span>
                        URL: <strong>{verificationResult.page_title || verificationResult.fetched_url}</strong>
                      </span>
                    )}
                    {typeof verificationResult.extracted_characters === 'number' && (
                      <span className="text-light-outline">
                        • {verificationResult.extracted_characters} chars extracted
                      </span>
                    )}
                  </div>
                )}

                {/* Summary Explanation */}
                <div className="space-y-1.5">
                  <h4 className="text-xs font-bold text-light-on-surface uppercase">Verification Summary</h4>
                  <div
                    id="verdict-explanation"
                    className="text-xs bg-light-surface-container-low p-3.5 rounded-md border border-light-outline-variant text-light-on-surface-variant leading-relaxed"
                  >
                    {verificationResult.explanation}
                  </div>
                </div>

                {inputMode === 'text' && originalVerifiedText && (
                  <div className="space-y-3 p-3.5 rounded-md border border-light-outline-variant bg-light-surface-container-low">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-xs font-bold text-light-on-surface uppercase">Revise &amp; Re-verify</h4>
                      {revisionResult && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-light-primary text-light-on-primary">
                          Revision {revisionResult.revision_id}
                        </span>
                      )}
                    </div>
                    <label htmlFor="revision-input" className="block text-[11px] font-semibold text-light-on-surface-variant">
                      Revised response
                    </label>
                    <textarea
                      id="revision-input"
                      value={revisionText}
                      onChange={(e) => setRevisionText(e.target.value)}
                      rows={4}
                      className="w-full text-xs p-3 border border-light-outline-variant bg-light-surface rounded-md focus:ring-2 focus:ring-light-primary/20"
                      placeholder="Enter a revised response that addresses the verification guidance."
                    />
                    <button
                      type="button"
                      onClick={handleRevision}
                      disabled={revisionLoading}
                      className="w-full py-2.5 bg-light-primary text-light-on-primary text-xs font-bold rounded-md disabled:opacity-50"
                    >
                      {revisionLoading ? 'Re-verifying Revision...' : 'Submit Revised Response'}
                    </button>
                    {revisionError && (
                      <div className="text-xs p-2.5 rounded-md bg-light-error-container text-light-on-error-container">
                        {revisionError}
                      </div>
                    )}
                    {revisionResult && (
                      <div className="space-y-2 pt-2 border-t border-light-outline-variant">
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                          <div className="p-2 rounded bg-light-surface text-center border border-light-outline-variant">
                            <span className="block text-[10px] text-light-outline">Original</span>
                            <span className="text-xs font-bold">{revisionResult.original_verification.verdict}</span>
                          </div>
                          <div className="p-2 rounded bg-light-surface text-center border border-light-outline-variant">
                            <span className="block text-[10px] text-light-outline">Revised</span>
                            <span className="text-xs font-bold">{revisionResult.revised_verification.verdict}</span>
                          </div>
                          <div className="p-2 rounded bg-light-surface text-center border border-light-outline-variant">
                            <span className="block text-[10px] text-light-outline">TrustScore Change</span>
                            <span className="text-xs font-bold">
                              {revisionResult.comparison.trust_score_delta >= 0 ? '+' : ''}
                              {revisionResult.comparison.trust_score_delta.toFixed(1)}
                            </span>
                          </div>
                          <div className="p-2 rounded bg-light-surface text-center border border-light-outline-variant">
                            <span className="block text-[10px] text-light-outline">Improved</span>
                            <span className="text-xs font-bold">
                              {revisionResult.comparison.improved ? 'YES' : 'NO'}
                            </span>
                          </div>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                          <div className="p-2 rounded bg-light-surface border border-light-outline-variant">
                            <strong>Before:</strong> {revisionResult.original_verification.reliability_score.toFixed(1)} / 100,
                            {' '}{revisionResult.comparison.flagged_claim_count_before} flagged span(s),
                            {' '}{revisionResult.comparison.unresolved_issue_count_before} issue(s).
                          </div>
                          <div className="p-2 rounded bg-light-surface border border-light-outline-variant">
                            <strong>After:</strong> {revisionResult.revised_verification.reliability_score.toFixed(1)} / 100,
                            {' '}{revisionResult.comparison.flagged_claim_count_after} flagged span(s),
                            {' '}{revisionResult.comparison.unresolved_issue_count_after} issue(s).
                          </div>
                        </div>
                        {revisionResult.comparison.guidance.length > 0 && (
                          <ul className="list-disc pl-4 text-[11px] text-light-on-surface-variant space-y-0.5">
                            {revisionResult.comparison.guidance.map((item, idx) => (
                              <li key={`${item}-${idx}`}>{item}</li>
                            ))}
                          </ul>
                        )}
                        {revisionResult.revised_verification.correction_recommendations.length > 0 && (
                          <div className="text-[11px] text-light-on-surface-variant">
                            <strong>Remaining correction guidance:</strong>{' '}
                            {revisionResult.revised_verification.correction_recommendations.join(' ')}
                          </div>
                        )}
                        {revisionOwnerToken && (
                          <button
                            type="button"
                            onClick={handleRevisionDeletion}
                            disabled={deletionLoading}
                            className="w-full py-2 bg-light-error-container text-light-on-error-container text-xs font-bold rounded-md disabled:opacity-50"
                          >
                            {deletionLoading ? 'Deleting Revision Chain...' : 'Delete Entire Revision Chain'}
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {/* Claim-Level Analysis & Evidence Provenance (includes SUPPORTED claims!) */}
                <div className="space-y-2">
                  <h4 className="text-xs font-bold text-light-on-surface uppercase">
                    Claim-Level Analysis &amp; Evidence Provenance ({displayClaims.length})
                  </h4>
                  {displayClaims.length > 0 ? (
                    <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                      {displayClaims.map((claim, idx) => {
                        const evidenceList = Array.isArray(claim.evidence) ? claim.evidence : [];
                        const isSup = claim.label === 'SUPPORTED';
                        const isContra = claim.label === 'CONTRADICTED';
                        const badgeCls = isSup
                          ? 'bg-status-green-container text-on-status-green-container'
                          : isContra
                            ? 'bg-light-error-container text-light-on-error-container'
                            : 'bg-status-purple-container text-on-status-purple-container';

                        return (
                          <div
                            key={`${claim.start}-${claim.end}-${idx}`}
                            className="p-3 rounded-md bg-light-surface-container-low border border-light-outline-variant text-xs space-y-1.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-light-on-surface">&quot;{claim.text}&quot;</span>
                              <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                                {claim.epistemic_type && (
                                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-light-surface-container text-light-primary border border-light-outline-variant">
                                    {claim.epistemic_type}
                                  </span>
                                )}
                                {claim.location && (
                                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-light-surface border border-light-outline-variant text-light-on-surface-variant">
                                    {claim.location}
                                  </span>
                                )}
                                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${badgeCls}`}>
                                  {claim.label}
                                </span>
                              </div>
                            </div>
                            {claim.citation_issues && claim.citation_issues.length > 0 && (
                              <div className="p-2 rounded bg-status-orange-container text-on-status-orange-container text-[11px] font-semibold">
                                {claim.citation_issues.join(' ')}
                              </div>
                            )}
                            {claim.reason && <p className="text-light-on-surface-variant">{claim.reason}</p>}
                            {claim.explanation && (
                              <p className="text-[11px] text-light-outline">{claim.explanation}</p>
                            )}
                            {evidenceList.length > 0 ? (
                              <div className="pt-1.5 border-t border-light-outline-variant/70 space-y-1">
                                {evidenceList.map((ev, evIdx) => {
                                  const rawUrl = typeof ev.source_url === 'string' ? ev.source_url.trim() : '';
                                  const hasValidUrl = Boolean(rawUrl && /^https?:\/\//i.test(rawUrl));
                                  return (
                                    <div key={ev.evidence_id || evIdx} className="text-[11px] text-light-on-surface-variant space-y-0.5">
                                      <div className="flex flex-wrap items-center gap-1.5">
                                        {ev.evidence_id && (
                                          <span className="font-mono font-semibold bg-light-surface border border-light-outline-variant px-1 rounded">
                                            {ev.evidence_id}
                                          </span>
                                        )}
                                        <span className="font-semibold text-light-on-surface">
                                          {ev.source_name || 'Unknown source'}
                                        </span>
                                        {ev.source_authority && (
                                          <span className="text-light-outline">• Authority: {ev.source_authority}</span>
                                        )}
                                        {typeof ev.relevance_score === 'number' && (
                                          <span className="text-light-outline">
                                            • Relevance: {(ev.relevance_score * 100).toFixed(0)}%
                                          </span>
                                        )}
                                      </div>
                                      {ev.evidence_text && <p className="text-light-on-surface-variant">{ev.evidence_text}</p>}
                                      {hasValidUrl ? (
                                        <a
                                          href={rawUrl}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="text-light-primary hover:underline font-semibold"
                                        >
                                          View Source ↗
                                        </a>
                                      ) : (
                                        <span className="text-light-outline italic">No external URL available</span>
                                      )}
                                    </div>
                                  );
                                })}
                              </div>
                            ) : (
                              <p className="text-[11px] text-light-outline italic">
                                No matching evidence records retrieved for this span.
                              </p>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <p className="text-xs text-light-on-surface-variant bg-light-surface-variant p-3 rounded-md border border-light-outline-variant">
                      No claim details returned ({verificationResult.claims_evaluated} claim evaluated).
                    </p>
                  )}
                </div>

                {/* Issues & Correction Recommendations */}
                {verificationResult.issues.length > 0 && (
                  <div className="space-y-1">
                    <h4 className="text-xs font-bold text-light-on-surface uppercase">Identified Issues</h4>
                    <ul className="list-disc pl-4 text-xs text-light-error space-y-0.5">
                      {verificationResult.issues.map((issue, i) => (
                        <li key={i}>{issue}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {verificationResult.correction_recommendations.length > 0 && (
                  <div className="space-y-1">
                    <h4 className="text-xs font-bold text-light-on-surface uppercase">Correction Recommendations</h4>
                    <ul className="list-disc pl-4 text-xs text-light-on-surface-variant space-y-0.5">
                      {verificationResult.correction_recommendations.map((rec, i) => (
                        <li key={i}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}
          </div>

          <div className="mt-4 pt-3 border-t border-light-outline-variant text-right">
            <span className="text-[10px] text-light-outline">
              {latency !== null
                ? `Response time: ${latency}ms • Verified via POST /api/v1/verify`
                : 'Ready • Calls POST /api/v1/verify'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};

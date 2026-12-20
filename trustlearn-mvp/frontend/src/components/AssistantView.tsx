import React, { useState } from 'react';
import type {
  TopicMasteryItem,
  TutorIntent,
  TutorMessageItemV1,
} from '../types/api';

interface AssistantViewProps {
  studentId: string;
  studentName: string;
  topics: TopicMasteryItem[];
  messages: TutorMessageItemV1[];
  loadingHistory: boolean;
  sending: boolean;
  error: string | null;
  onRetryHistory: () => void;
  onSendMessage: (payload: {
    message: string;
    topic_id?: string | null;
    intent?: TutorIntent;
  }) => Promise<void>;
  onClearConversation: () => Promise<void>;
  compact?: boolean;
}

const STARTER_PROMPTS: Array<{ label: string; prompt: string; category: string }> = [
  {
    label: 'Where do I take an assessment?',
    prompt: 'Where do I take an assessment?',
    category: 'Navigation',
  },
  {
    label: 'How do I verify a PDF?',
    prompt: 'How do I verify a PDF?',
    category: 'Navigation',
  },
  {
    label: 'Explain stacks (LIFO)',
    prompt: 'Explain how a stack operates in LIFO order.',
    category: 'Learning Tutor',
  },
  {
    label: 'What should I study next?',
    prompt: 'What should I study next based on my weak topics?',
    category: 'Personalized',
  },
];

export const AssistantView: React.FC<AssistantViewProps> = ({
  studentId,
  studentName,
  topics,
  messages,
  loadingHistory,
  sending,
  error,
  onRetryHistory,
  onSendMessage,
  onClearConversation,
  compact = false,
}) => {
  const [inputText, setInputText] = useState<string>('');
  const [selectedTopicId, setSelectedTopicId] = useState<string>('');
  const [selectedIntent, setSelectedIntent] = useState<TutorIntent>('explanation');
  const [expandedReportIds, setExpandedReportIds] = useState<Record<number, boolean>>({});
  const [clearing, setClearing] = useState<boolean>(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = inputText.trim();
    if (!trimmed || sending) return;
    setInputText('');
    await onSendMessage({
      message: trimmed,
      topic_id: selectedTopicId || null,
      intent: selectedIntent,
    });
  };

  const handleClear = async () => {
    if (clearing || messages.length === 0) return;
    setClearing(true);
    try {
      await onClearConversation();
    } finally {
      setClearing(false);
    }
  };

  const toggleReport = (messageId: number) => {
    setExpandedReportIds((prev) => ({ ...prev, [messageId]: !prev[messageId] }));
  };

  const getDecisionBadge = (msg: TutorMessageItemV1) => {
    if (msg.release_decision === 'BLOCK') {
      return {
        label: 'BLOCKED (WITHHELD)',
        cls: 'bg-light-error-container text-light-on-error-container border border-light-error/30',
      };
    }
    if (msg.release_decision === 'REVIEW') {
      return {
        label: 'REVIEW REQUIRED',
        cls: 'bg-status-orange-container text-on-status-orange-container border border-amber-300',
      };
    }
    return {
      label: msg.verification_request_id ? 'VERIFIED (RELEASED)' : 'PLATFORM / GUIDANCE',
      cls: 'bg-status-green-container text-on-status-green-container border border-emerald-200',
    };
  };

  return (
    <div
      className={
        compact
          ? 'w-full flex flex-col gap-3 p-3'
          : 'tab-page p-gutter-md lg:p-gutter-lg max-w-[1440px] w-full mx-auto flex flex-col gap-gutter-md'
      }
      id="tab-assistant"
    >
      {/* Header */}
      <section className="bg-light-surface rounded-xl border border-light-outline-variant p-gutter-lg shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-secondary-blue text-light-primary text-xs font-bold">
            <span className="material-symbols-outlined text-[16px]">smart_toy</span>
            <span>TrustLearn AI Assistant (Offline Retrieval-Grounded)</span>
          </div>
          <h1 className="font-display text-display-lg-mobile md:text-display-lg text-light-on-surface">
            AI Learning &amp; Navigation Assistant
          </h1>
          <p className="font-body text-body-md text-light-on-surface-variant max-w-2xl">
            Ask how to use TrustLearn, get grounded Computer Science explanations, or ask what to
            study next for <strong>{studentName || studentId}</strong>. Educational answers are
            checked through TrustLearn&apos;s pre-delivery verification gate before display.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleClear()}
          disabled={clearing || messages.length === 0 || sending}
          className="px-4 py-2 rounded-xl border border-light-outline-variant bg-warm-cream hover:bg-slate-100 disabled:opacity-50 text-xs font-bold text-slate-700 shrink-0 cursor-pointer transition-colors"
        >
          {clearing ? 'Clearing...' : 'Clear Conversation'}
        </button>
      </section>

      {/* Quick Starter Prompts */}
      <div className="flex flex-wrap gap-2">
        {STARTER_PROMPTS.map((sp) => (
          <button
            key={sp.label}
            type="button"
            disabled={sending}
            onClick={() =>
              void onSendMessage({
                message: sp.prompt,
                topic_id: selectedTopicId || null,
                intent: selectedIntent,
              })
            }
            className="px-3 py-1.5 rounded-full bg-light-surface border border-light-outline-variant hover:bg-secondary-blue text-xs font-semibold text-light-on-surface transition-colors cursor-pointer disabled:opacity-50"
          >
            <span className="text-light-primary font-bold mr-1">[{sp.category}]</span>
            {sp.label}
          </button>
        ))}
      </div>

      {/* Error Banner */}
      {error && (
        <div
          role="alert"
          className="p-4 rounded-xl bg-light-error-container border border-light-error text-light-on-error-container text-xs flex items-center justify-between gap-3"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={onRetryHistory}
            className="px-3 py-1.5 rounded-lg bg-light-error text-white font-bold cursor-pointer shrink-0"
          >
            Retry
          </button>
        </div>
      )}

      {/* Conversation History */}
      <section className="bg-light-surface rounded-xl border border-light-outline-variant shadow-sm p-gutter-lg flex flex-col gap-4 min-h-[360px] max-h-[540px] overflow-y-auto">
        {loadingHistory ? (
          <div className="py-12 text-center text-xs font-semibold text-slate-500">
            Loading conversation history...
          </div>
        ) : messages.length === 0 ? (
          <div className="py-12 text-center space-y-2">
            <span className="material-symbols-outlined text-3xl text-light-primary">
              forum
            </span>
            <p className="font-title text-title-md text-light-on-surface">
              Start a conversation with TrustLearn Assistant
            </p>
            <p className="text-xs text-light-on-surface-variant max-w-md mx-auto">
              Try asking &quot;Where do I take an assessment?&quot;, &quot;Explain binary search&quot;, or
              &quot;What should I study next?&quot;.
            </p>
          </div>
        ) : (
          messages.map((msg) => {
            const isStudent = msg.role === 'student';
            const badge = !isStudent ? getDecisionBadge(msg) : null;
            const reportOpen = Boolean(expandedReportIds[msg.message_id]);

            return (
              <div
                key={msg.message_id}
                data-testid={`tutor-message-${msg.message_id}`}
                className={`flex flex-col ${isStudent ? 'items-end' : 'items-start'} gap-1.5`}
              >
                <div
                  className={`max-w-3xl rounded-2xl p-4 text-sm space-y-2 ${
                    isStudent
                      ? 'bg-light-primary text-light-on-primary rounded-br-sm'
                      : msg.release_decision === 'BLOCK'
                        ? 'bg-light-error-container/70 border border-light-error text-light-on-error-container rounded-bl-sm'
                        : 'bg-warm-cream/70 border border-light-outline-variant text-light-on-surface rounded-bl-sm'
                  }`}
                >
                  {!isStudent && badge && (
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-1 border-b border-slate-200/70">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${badge.cls}`}>
                        {badge.label}
                      </span>
                      {msg.verification_report && (
                        <button
                          type="button"
                          onClick={() => toggleReport(msg.message_id)}
                          className="text-[11px] font-bold text-light-primary hover:underline cursor-pointer"
                        >
                          {reportOpen ? 'Hide Verification Report' : 'Inspect Verification Report'}
                        </button>
                      )}
                    </div>
                  )}

                  <div className="whitespace-pre-line leading-relaxed text-xs sm:text-sm">
                    {msg.message_text}
                  </div>

                  {!isStudent && msg.sources && msg.sources.length > 0 && (
                    <div className="pt-2 border-t border-slate-200/70 flex flex-wrap gap-1.5">
                      {msg.sources.slice(0, 3).map((src, i) => (
                        <span
                          key={`${src.id}-${i}`}
                          className="text-[10px] px-2 py-0.5 rounded-md bg-white border border-slate-200 text-slate-600"
                        >
                          {src.source_name}: {src.id}
                        </span>
                      ))}
                    </div>
                  )}

                  {!isStudent && reportOpen && msg.verification_report && (
                    <div
                      data-testid={`verification-report-${msg.message_id}`}
                      className="mt-2 p-3 rounded-xl bg-white border border-slate-200 text-xs space-y-2 text-slate-700"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 font-bold">
                        <span>
                          TrustScore: {msg.verification_report.reliability_score.toFixed(1)} / 100
                        </span>
                        <span className="uppercase text-light-primary">
                          Verdict: {msg.verification_report.verdict}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-600">
                        {msg.verification_report.explanation}
                      </p>
                      {msg.verification_report.claim_details &&
                        msg.verification_report.claim_details.length > 0 && (
                          <div className="space-y-1">
                            {msg.verification_report.claim_details.map((c, cIdx) => (
                              <div
                                key={cIdx}
                                className="p-2 rounded bg-slate-50 border border-slate-200/70 text-[11px]"
                              >
                                <div className="flex items-center justify-between gap-2 font-semibold">
                                  <span className="truncate">&quot;{c.text}&quot;</span>
                                  <span className="shrink-0 font-bold">{c.label}</span>
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}

        {sending && (
          <div className="flex items-center gap-2 text-xs font-semibold text-light-primary">
            <span className="inline-block w-4 h-4 border-2 border-light-primary border-t-transparent rounded-full animate-spin" />
            <span>Retrieving grounded sources and running pre-delivery verification...</span>
          </div>
        )}
      </section>

      {/* Input Form */}
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="bg-light-surface rounded-xl border border-light-outline-variant shadow-sm p-4 space-y-3"
      >
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Optional Topic Context"
            value={selectedTopicId}
            onChange={(e) => setSelectedTopicId(e.target.value)}
            disabled={sending}
            className="px-3 py-1.5 rounded-lg bg-warm-cream/60 border border-light-outline-variant text-xs font-semibold text-slate-700"
          >
            <option value="">Auto-detect topic / general help</option>
            {topics.map((t) => (
              <option key={t.topic_id} value={t.topic_id}>
                {t.topic_name} ({Math.round(t.assessment_score)}%)
              </option>
            ))}
          </select>

          <select
            aria-label="Response Mode"
            value={selectedIntent}
            onChange={(e) => setSelectedIntent(e.target.value as TutorIntent)}
            disabled={sending}
            className="px-3 py-1.5 rounded-lg bg-warm-cream/60 border border-light-outline-variant text-xs font-semibold text-slate-700"
          >
            <option value="explanation">Explanation</option>
            <option value="example">Example</option>
            <option value="hint">Guided Hint</option>
            <option value="practice">Practice Guidance</option>
          </select>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5">
          <input
            type="text"
            aria-label="Ask TrustLearn AI Assistant"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            disabled={sending}
            placeholder="Ask about TrustLearn navigation, a CS concept, or what to study next..."
            className="flex-1 px-4 py-2.5 rounded-xl bg-warm-cream/60 border border-light-outline-variant text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-light-primary/30"
          />
          <button
            type="submit"
            disabled={sending || !inputText.trim()}
            className="px-5 py-2.5 rounded-xl bg-light-primary hover:bg-blue-900 disabled:opacity-50 text-white text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer transition-colors"
          >
            <span className="material-symbols-outlined text-[16px]">send</span>
            {sending ? 'Sending...' : 'Send'}
          </button>
        </div>
      </form>
    </div>
  );
};

import React from 'react';
import { AssistantView } from './AssistantView';
import { TrustLearnIllustration } from './illustrations/TrustLearnIllustration';
import type { TopicMasteryItem, TutorIntent, TutorMessageItemV1 } from '../types/api';

interface FloatingAssistantProps {
  open: boolean;
  onToggle: () => void;
  onClose: () => void;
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
}

export const FloatingAssistant: React.FC<FloatingAssistantProps> = ({
  open,
  onToggle,
  onClose,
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
}) => {
  return (
    <>
      {open && (
        <section
          aria-label="TrustLearn Floating AI Assistant"
          className="fixed bottom-24 right-4 sm:right-6 z-50 w-[calc(100vw-2rem)] sm:w-[440px] max-h-[78vh] rounded-2xl border border-[#E2D9CE] bg-[#FFF5ED] shadow-2xl flex flex-col overflow-hidden"
        >
          {/* Floating Panel Header */}
          <div className="px-4 py-3 bg-[#153F34] text-white flex items-center justify-between gap-3 shrink-0">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-full bg-[#EDF7FF] flex items-center justify-center overflow-hidden shrink-0">
                <TrustLearnIllustration slot="assistant" size="sm" className="scale-75" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-bold leading-tight truncate">TrustLearn AI Assistant</p>
                <p className="text-[11px] text-[#E9BD72] font-medium truncate">
                  Verified Pre-Delivery Tutor
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close AI Assistant"
              className="w-8 h-8 rounded-lg text-white/80 hover:text-white hover:bg-white/10 inline-flex items-center justify-center transition-colors cursor-pointer shrink-0"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                close
              </span>
            </button>
          </div>

          {/* Scrollable Assistant Body */}
          <div className="flex-1 overflow-y-auto bg-[#FFF5ED]">
            <AssistantView
              compact
              studentId={studentId}
              studentName={studentName}
              topics={topics}
              messages={messages}
              loadingHistory={loadingHistory}
              sending={sending}
              error={error}
              onRetryHistory={onRetryHistory}
              onSendMessage={onSendMessage}
              onClearConversation={onClearConversation}
            />
          </div>
        </section>
      )}

      {/* Bottom-Right Floating Launcher */}
      <button
        type="button"
        onClick={onToggle}
        aria-label="AI Assistant"
        aria-expanded={open}
        title="Open TrustLearn AI Assistant"
        className="fixed bottom-5 right-5 z-50 w-14 h-14 rounded-full bg-[#153F34] text-white shadow-xl hover:bg-[#1E5647] hover:scale-105 active:scale-95 transition-all duration-200 flex items-center justify-center cursor-pointer ring-4 ring-[#EDF7FF]"
      >
        <span className="material-symbols-outlined text-[26px]" aria-hidden="true">
          {open ? 'close' : 'smart_toy'}
        </span>
        {!open && (
          <span
            className="absolute top-1.5 right-1.5 w-3 h-3 rounded-full bg-[#E9BD72] border-2 border-[#153F34]"
            aria-hidden="true"
          />
        )}
      </button>
    </>
  );
};

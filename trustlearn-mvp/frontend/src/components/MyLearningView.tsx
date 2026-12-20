import React, { useCallback, useEffect, useState } from 'react';
import { fetchTopicQuestions } from '../services/api';
import type {
  AssessmentRecordV1,
  AssessmentSubmitRequestV1,
  ContentItemV1,
  LearningProgressItemV1,
  ProgressStatus,
  QuestionOptionKey,
  TopicMasteryItem,
  TopicQuestionItemV1,
} from '../types/api';

interface MyLearningViewProps {
  studentId: string;
  contentCatalog: ContentItemV1[];
  progressItems: LearningProgressItemV1[];
  loading: boolean;
  error: string | null;
  actionError?: string | null;
  busyContentId?: string | null;
  onRetry: () => void;
  onViewLesson: (contentId: string) => void | Promise<void>;
  onStartLesson: (contentId: string) => void | Promise<void>;
  onUpdateProgress: (contentId: string, progressPercent: number) => void | Promise<void>;
  onCompleteLesson: (contentId: string) => void | Promise<void>;
  topicsList?: TopicMasteryItem[];
  assessments?: AssessmentRecordV1[];
  submittingAssessment?: boolean;
  assessmentResult?: AssessmentRecordV1 | null;
  assessmentError?: string | null;
  onSubmitAssessment?: (payload: AssessmentSubmitRequestV1) => void | Promise<void>;
  mode?: 'all' | 'modules' | 'assessments';
  focusedContentId?: string | null;
  onFocusContent?: (contentId: string | null) => void;
  preselectedTopicId?: string | null;
  preselectedContentId?: string | null;
  onTakeTopicAssessment?: (topicId: string, contentId: string) => void;
}

export const MyLearningView: React.FC<MyLearningViewProps> = ({
  studentId,
  contentCatalog,
  progressItems,
  loading,
  error,
  actionError = null,
  busyContentId = null,
  onRetry,
  onViewLesson,
  onStartLesson,
  onUpdateProgress,
  onCompleteLesson,
  topicsList = [],
  assessments = [],
  submittingAssessment = false,
  assessmentResult = null,
  assessmentError = null,
  onSubmitAssessment,
  mode = 'all',
  focusedContentId = null,
  onFocusContent,
  preselectedTopicId = null,
  preselectedContentId = null,
  onTakeTopicAssessment,
}) => {
  const [statusFilter, setStatusFilter] = useState<'all' | ProgressStatus>('all');
  const [expandedContentId, setExpandedContentId] = useState<string | null>(null);
  const [localFocusedId, setLocalFocusedId] = useState<string | null>(null);
  const activeFocusedId = focusedContentId ?? localFocusedId;
  const setFocusedId = (id: string | null) => {
    setLocalFocusedId(id);
    onFocusContent?.(id);
  };

  // Derive available topics from mastery topicsList or fallback to unique topics in contentCatalog
  const availableTopics =
    topicsList.length > 0
      ? topicsList.map((t) => ({
          topic_id: t.topic_id,
          topic_name: t.topic_name,
          current_mastery: t.assessment_score,
        }))
      : Array.from(
          new Map(
            contentCatalog.map((c) => [
              c.topic_id,
              { topic_id: c.topic_id, topic_name: c.topic_name, current_mastery: null as number | null },
            ])
          ).values()
        );

  const [selectedTopicId, setSelectedTopicId] = useState<string>(
    availableTopics[0]?.topic_id || ''
  );
  const [selectedContentId, setSelectedContentId] = useState<string>('');
  const [questions, setQuestions] = useState<TopicQuestionItemV1[]>([]);
  const [loadingQuestions, setLoadingQuestions] = useState<boolean>(false);
  const [questionsError, setQuestionsError] = useState<string | null>(null);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<string, QuestionOptionKey>>({});
  const [quizAttemptKey, setQuizAttemptKey] = useState<string>(
    () => `assess-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
  );
  const [localValidationError, setLocalValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (preselectedTopicId && availableTopics.some((t) => t.topic_id === preselectedTopicId)) {
      setSelectedTopicId(preselectedTopicId);
    } else if (!selectedTopicId && availableTopics.length > 0) {
      setSelectedTopicId(availableTopics[0].topic_id);
    } else if (
      selectedTopicId &&
      availableTopics.length > 0 &&
      !availableTopics.some((t) => t.topic_id === selectedTopicId)
    ) {
      setSelectedTopicId(availableTopics[0].topic_id);
    }
  }, [availableTopics, selectedTopicId, preselectedTopicId]);

  useEffect(() => {
    if (preselectedContentId) {
      setSelectedContentId(preselectedContentId);
    }
  }, [preselectedContentId]);

  const loadQuestionsForTopic = useCallback(async (topicId: string) => {
    if (!topicId) {
      setQuestions([]);
      return;
    }
    setLoadingQuestions(true);
    setQuestionsError(null);
    setSelectedAnswers({});
    setLocalValidationError(null);
    setQuizAttemptKey(`assess-${studentId}-${topicId}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
    try {
      const res = await fetchTopicQuestions(topicId, 10);
      setQuestions(res.questions);
    } catch (err: unknown) {
      setQuestions([]);
      setQuestionsError(
        err instanceof Error ? err.message : 'Unable to load topic questions.'
      );
    } finally {
      setLoadingQuestions(false);
    }
  }, [studentId]);

  useEffect(() => {
    if (!onSubmitAssessment || mode === 'modules' || !selectedTopicId) return;
    void loadQuestionsForTopic(selectedTopicId);
  }, [onSubmitAssessment, mode, selectedTopicId, loadQuestionsForTopic]);

  const progressByContent = new Map<string, LearningProgressItemV1>(
    progressItems.map((item) => [item.content_id, item])
  );

  const mergedLessons = contentCatalog.map((content) => {
    const progress = progressByContent.get(content.content_id);
    const status: ProgressStatus = progress?.status || 'not_started';
    const progressPercent = progress ? Math.round(progress.progress_percent) : 0;
    return {
      content,
      progress,
      status,
      progressPercent,
    };
  });

  const filteredLessons =
    statusFilter === 'all'
      ? mergedLessons
      : mergedLessons.filter((lesson) => lesson.status === statusFilter);

  const inProgressCount = mergedLessons.filter((l) => l.status === 'in_progress').length;
  const completedCount = mergedLessons.filter((l) => l.status === 'completed').length;

  const handleToggleDetails = (contentId: string) => {
    const opening = expandedContentId !== contentId;
    setExpandedContentId(opening ? contentId : null);
    if (opening) {
      void onViewLesson(contentId);
    }
  };

  const handleAssessmentSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalValidationError(null);
    if (!onSubmitAssessment || submittingAssessment) return;

    if (!selectedTopicId) {
      setLocalValidationError('Please select a topic for the assessment.');
      return;
    }

    if (questions.length === 0) {
      setLocalValidationError('No questions are loaded for the selected topic.');
      return;
    }

    const unansweredCount = questions.filter((q) => !selectedAnswers[q.question_id]).length;
    if (unansweredCount > 0) {
      setLocalValidationError(
        `Please answer all ${questions.length} questions before submitting (${unansweredCount} remaining).`
      );
      return;
    }

    await onSubmitAssessment({
      topic_id: selectedTopicId,
      answers: questions.map((q) => ({
        question_id: q.question_id,
        selected_option: selectedAnswers[q.question_id],
      })),
      content_id: selectedContentId || null,
      idempotency_key: quizAttemptKey,
    });
  };

  return (
    <div className="tab-page p-6 lg:p-8 space-y-6" id="tab-learning">
      {/* LMS Header Hero */}
      <section className="bg-light-surface rounded-2xl border border-slate-200/80 card-shadow p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-secondary-blue text-light-primary text-xs font-bold">
            <span className="material-symbols-outlined text-[16px]">
              {mode === 'assessments' ? 'quiz' : 'menu_book'}
            </span>
            <span>{mode === 'assessments' ? 'Practice & Assessments' : 'My Learning'}</span>
          </div>
          <h2 className="text-2xl font-extrabold font-heading text-slate-900">
            {mode === 'assessments'
              ? 'Practice & Topic Assessments'
              : 'Learning Modules & Progress'}
          </h2>
          <p className="text-sm text-slate-600">
            {mode === 'assessments'
              ? 'Submit topic assessments to update your mastery profile and refresh your learning path.'
              : 'Track your active study modules, completion progress, and lesson objectives.'}
          </p>
          {mode !== 'assessments' && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <span className="text-xs font-bold text-light-primary bg-secondary-blue border border-blue-200 px-3 py-1.5 rounded-xl">
                {inProgressCount} In Progress
              </span>
              <span className="text-xs font-bold text-status-green bg-emerald-50 border border-emerald-200 px-3 py-1.5 rounded-xl">
                {completedCount} Completed
              </span>
            </div>
          )}
        </div>

        {/* 3D Asset Slot */}
        {mode !== 'assessments' && (
          <div
            data-3d-slot="my-learning-progress-blocks"
            data-asset-type="glb-gltf-or-png"
            className="w-full lg:w-56 h-28 rounded-2xl bg-secondary-blue/70 border border-blue-200/70 flex flex-col items-center justify-center text-center p-4 shrink-0"
          >
            <span className="material-symbols-outlined text-3xl text-light-primary mb-1">
              deployed_code
            </span>
            <span className="text-[11px] font-bold uppercase tracking-wider text-light-primary">
              Progress Blocks 3D
            </span>
            <span className="text-[11px] text-slate-500">GLB/GLTF Slot Ready</span>
          </div>
        )}
      </section>

      {/* Topic Assessment Submission Card */}
      {onSubmitAssessment && mode !== 'modules' && (
        <section className="bg-light-surface rounded-2xl border border-slate-200/80 card-shadow p-6 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h3 className="text-lg font-extrabold font-heading text-slate-900 flex items-center gap-2">
                <span className="material-symbols-outlined text-light-primary">quiz</span>
                Topic Mastery Assessment
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Answer all topic questions below. Your responses are graded on the server to update
                mastery and refresh personalized recommendations.
              </p>
            </div>
            {assessments.length > 0 && (
              <span className="text-xs font-semibold text-slate-500">
                {assessments.length} recorded assessment{assessments.length === 1 ? '' : 's'}
              </span>
            )}
          </div>

          <form onSubmit={(e) => void handleAssessmentSubmit(e)} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label
                  htmlFor="assessment-topic-select"
                  className="block text-xs font-bold text-slate-600 mb-1"
                >
                  Topic
                </label>
                <select
                  id="assessment-topic-select"
                  value={selectedTopicId}
                  onChange={(e) => setSelectedTopicId(e.target.value)}
                  disabled={availableTopics.length === 0 || submittingAssessment}
                  className="w-full px-3 py-2 bg-warm-cream/60 border border-slate-200 rounded-xl text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-light-primary"
                >
                  {availableTopics.length === 0 ? (
                    <option value="">No topics available</option>
                  ) : (
                    availableTopics.map((t) => (
                      <option key={t.topic_id} value={t.topic_id}>
                        {t.topic_name}
                        {t.current_mastery !== null ? ` (${Math.round(t.current_mastery)}%)` : ''}
                      </option>
                    ))
                  )}
                </select>
              </div>

              <div>
                <label
                  htmlFor="assessment-content-select"
                  className="block text-xs font-bold text-slate-600 mb-1"
                >
                  Related Lesson (Optional)
                </label>
                <select
                  id="assessment-content-select"
                  value={selectedContentId}
                  onChange={(e) => setSelectedContentId(e.target.value)}
                  disabled={submittingAssessment}
                  className="w-full px-3 py-2 bg-warm-cream/60 border border-slate-200 rounded-xl text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-light-primary"
                >
                  <option value="">General topic assessment</option>
                  {contentCatalog
                    .filter((c) => !selectedTopicId || c.topic_id === selectedTopicId)
                    .map((c) => (
                      <option key={c.content_id} value={c.content_id}>
                        {c.title} ({c.content_id})
                      </option>
                    ))}
                </select>
              </div>
            </div>

            {loadingQuestions ? (
              <div className="p-6 text-center rounded-xl bg-warm-cream/50 border border-slate-200/80 text-xs font-semibold text-slate-600">
                Loading questions for {selectedTopicId}...
              </div>
            ) : questionsError ? (
              <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center justify-between gap-3">
                <span>{questionsError}</span>
                <button
                  type="button"
                  onClick={() => void loadQuestionsForTopic(selectedTopicId)}
                  className="px-3 py-1.5 bg-rose-600 text-white rounded-lg font-bold cursor-pointer shrink-0"
                >
                  Retry
                </button>
              </div>
            ) : questions.length === 0 ? (
              <div className="p-4 rounded-xl bg-warm-cream/50 border border-slate-200/80 text-xs text-slate-600">
                No assessment questions are available for this topic yet.
              </div>
            ) : (
              <div className="space-y-3">
                {questions.map((q, qIdx) => (
                  <fieldset
                    key={q.question_id}
                    className="p-4 rounded-xl bg-warm-cream/40 border border-slate-200/80 space-y-2.5"
                  >
                    <legend className="text-xs font-bold text-slate-900 px-1">
                      Q{qIdx + 1}. {q.question_text}{' '}
                      <span className="ml-1.5 text-[10px] font-semibold uppercase px-2 py-0.5 rounded-full bg-secondary-blue text-light-primary">
                        {q.difficulty}
                      </span>
                    </legend>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {(['A', 'B', 'C', 'D'] as const).map((optKey) => {
                        const checked = selectedAnswers[q.question_id] === optKey;
                        return (
                          <label
                            key={optKey}
                            className={`flex items-start gap-2.5 p-2.5 rounded-lg border text-xs cursor-pointer transition-colors ${
                              checked
                                ? 'bg-secondary-blue border-light-primary text-slate-900 font-semibold'
                                : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                            }`}
                          >
                            <input
                              type="radio"
                              name={`question-${q.question_id}`}
                              value={optKey}
                              checked={checked}
                              disabled={submittingAssessment}
                              onChange={() =>
                                setSelectedAnswers((prev) => ({
                                  ...prev,
                                  [q.question_id]: optKey,
                                }))
                              }
                              className="mt-0.5 accent-light-primary"
                            />
                            <span>
                              <strong className="mr-1">{optKey}.</strong>
                              {q.options[optKey]}
                            </span>
                          </label>
                        );
                      })}
                    </div>
                  </fieldset>
                ))}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <button
                type="submit"
                disabled={
                  submittingAssessment ||
                  loadingQuestions ||
                  questions.length === 0 ||
                  availableTopics.length === 0
                }
                className="px-4 py-2.5 bg-light-primary hover:bg-blue-900 disabled:opacity-50 text-white rounded-xl text-xs font-bold inline-flex items-center gap-2 cursor-pointer transition-colors"
              >
                <span className="material-symbols-outlined text-[16px]">assignment_turned_in</span>
                {submittingAssessment ? 'Grading & Saving...' : 'Submit Answers'}
              </button>

              {questions.length > 0 && (
                <span className="text-xs text-slate-500">
                  Answered {Object.keys(selectedAnswers).length} of {questions.length}
                </span>
              )}
            </div>
          </form>

          {(localValidationError || assessmentError) && (
            <div
              role="alert"
              className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-700 text-xs font-semibold"
            >
              {localValidationError || assessmentError}
            </div>
          )}

          {assessmentResult && (() => {
            const prevScore =
              assessmentResult.previous_mastery_score ?? assessmentResult.updated_mastery_score;
            const masteryDelta = assessmentResult.updated_mastery_score - prevScore;
            return (
              <div
                data-testid="assessment-confirmation"
                className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-900 text-xs space-y-3"
              >
                <div className="space-y-1">
                  <div className="font-bold flex items-center gap-1.5">
                    <span className="material-symbols-outlined text-[18px] text-status-green">
                      check_circle
                    </span>
                    <span>
                      Server-graded result for {assessmentResult.topic_name || assessmentResult.topic_id}:{' '}
                      {Math.round(assessmentResult.assessment_score)}% (
                      {assessmentResult.questions_correct}/{assessmentResult.questions_attempted})
                    </span>
                  </div>
                  <p className="text-emerald-800">
                    Mastery updated from{' '}
                    <strong>{Math.round(prevScore)}%</strong> to{' '}
                    <strong>{Math.round(assessmentResult.updated_mastery_score)}%</strong> (
                    {masteryDelta >= 0 ? '+' : ''}
                    {Math.round(masteryDelta)}%). Recommendations have been refreshed.
                  </p>
                </div>

                {assessmentResult.question_results && assessmentResult.question_results.length > 0 && (
                  <div className="space-y-2 pt-2 border-t border-emerald-200/80">
                    <p className="font-bold text-emerald-950">Question Feedback</p>
                    {assessmentResult.question_results.map((qr) => (
                      <div
                        key={qr.question_id}
                        className={`p-2.5 rounded-lg border text-xs space-y-1 ${
                          qr.is_correct
                            ? 'bg-white/80 border-emerald-200 text-emerald-900'
                            : 'bg-rose-50 border-rose-200 text-rose-900'
                        }`}
                      >
                        <div className="font-semibold flex items-center justify-between gap-2">
                          <span>{qr.question_text}</span>
                          <span className="shrink-0 font-bold">
                            {qr.is_correct ? 'Correct' : `Incorrect (Correct: ${qr.correct_option})`}
                          </span>
                        </div>
                        <p className="text-[11px] opacity-90">{qr.explanation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })()}

          {assessments.length > 0 && (
            <div className="pt-2 border-t border-slate-100">
              <p className="text-xs font-bold text-slate-600 mb-2">Recent Assessments</p>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {assessments.slice(0, 3).map((item) => {
                  const prev = item.previous_mastery_score ?? item.updated_mastery_score;
                  return (
                    <div
                      key={item.assessment_id}
                      className="p-3 rounded-xl bg-warm-cream/60 border border-slate-200/80 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between font-bold text-slate-800">
                        <span className="truncate">{item.topic_name || item.topic_id}</span>
                        <span className="text-light-primary">{Math.round(item.assessment_score)}%</span>
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Mastery: {Math.round(prev)}% → {Math.round(item.updated_mastery_score)}%
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </section>
      )}

      {mode !== 'assessments' && (
        <>
          {/* Focused Lesson Reader Panel */}
          {activeFocusedId && (() => {
            const activeLesson = mergedLessons.find(
              (l) => l.content.content_id === activeFocusedId
            );
            if (!activeLesson) return null;
            const { content: lc, status: lStatus, progressPercent: lPct } = activeLesson;
            const rawUrl = typeof lc.source_url === 'string' ? lc.source_url.trim() : '';
            const hasValidUrl = Boolean(rawUrl && /^https?:\/\//i.test(rawUrl));
            const isBusy = busyContentId === lc.content_id;

            return (
              <section
                data-testid="lesson-reader-panel"
                className="bg-light-surface rounded-2xl border-2 border-light-primary/30 card-shadow p-6 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-bold text-light-primary bg-secondary-blue px-2.5 py-1 rounded-lg">
                        {lc.topic_name}
                      </span>
                      <span className="text-xs font-semibold text-slate-600 bg-warm-cream px-2.5 py-1 rounded-lg">
                        {lc.content_type} • {lc.difficulty} • {lc.estimated_minutes} min
                      </span>
                      {lc.synthetic && (
                        <span className="text-[11px] font-bold text-amber-800 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-full">
                          Synthetic Authoring
                        </span>
                      )}
                    </div>
                    <h3 className="text-xl font-extrabold font-heading text-slate-900">
                      {lc.title}
                    </h3>
                  </div>

                  <button
                    type="button"
                    onClick={() => setFocusedId(null)}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50 cursor-pointer"
                  >
                    Close Reader
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 bg-warm-cream/60 rounded-xl p-4 border border-slate-200/80 text-xs">
                  <div className="space-y-1.5">
                    <p className="font-bold text-slate-800 uppercase tracking-wide text-[11px]">
                      Lesson Overview
                    </p>
                    <p className="text-slate-700 leading-relaxed">{lc.description}</p>
                  </div>
                  <div className="space-y-1.5">
                    <p className="font-bold text-slate-800 uppercase tracking-wide text-[11px]">
                      Learning Objective &amp; Source
                    </p>
                    <p className="text-slate-700 leading-relaxed">{lc.learning_objective}</p>
                    <p className="text-[11px] text-slate-500">
                      Source: <strong>{lc.source_name || 'TrustLearn Curriculum'}</strong> ({lc.source_type})
                    </p>
                    {hasValidUrl && (
                      <a
                        href={rawUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-bold text-light-primary hover:underline"
                      >
                        Open Primary Resource ↗
                      </a>
                    )}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-bold text-slate-700">
                    <span>Lesson Progress ({lStatus.replace('_', ' ')})</span>
                    <span>{lPct}%</span>
                  </div>
                  <div className="h-2.5 w-full bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${
                        lStatus === 'completed' ? 'bg-status-green' : 'bg-light-primary'
                      }`}
                      style={{ width: `${lPct}%` }}
                    />
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  <div className="flex flex-wrap items-center gap-2">
                    {lStatus === 'not_started' && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void onStartLesson(lc.content_id)}
                        className="px-3.5 py-2 bg-light-primary hover:bg-blue-900 disabled:opacity-50 text-white rounded-xl text-xs font-bold cursor-pointer"
                      >
                        Start Lesson
                      </button>
                    )}
                    {lStatus !== 'completed' && (
                      <>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() =>
                            void onUpdateProgress(lc.content_id, Math.min(100, lPct + 25))
                          }
                          className="px-3.5 py-2 bg-slate-100 hover:bg-slate-200 disabled:opacity-50 text-slate-700 rounded-xl text-xs font-bold cursor-pointer"
                        >
                          Update Progress (+25%)
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void onCompleteLesson(lc.content_id)}
                          className="px-3.5 py-2 bg-status-green hover:bg-emerald-800 disabled:opacity-50 text-white rounded-xl text-xs font-bold cursor-pointer"
                        >
                          Mark Lesson Complete
                        </button>
                      </>
                    )}
                  </div>

                  {onTakeTopicAssessment && (
                    <button
                      type="button"
                      onClick={() => onTakeTopicAssessment(lc.topic_id, lc.content_id)}
                      className="px-4 py-2 bg-secondary-blue hover:bg-blue-100 text-light-primary border border-blue-200 rounded-xl text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer"
                    >
                      <span className="material-symbols-outlined text-[16px]">quiz</span>
                      Practice &amp; Take Topic Quiz
                    </button>
                  )}
                </div>
              </section>
            );
          })()}

          {/* Status filter bar */}
          <div className="flex flex-wrap items-center gap-2">
        {(['all', 'not_started', 'in_progress', 'completed'] as const).map((status) => (
          <button
            key={status}
            type="button"
            onClick={() => setStatusFilter(status)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-colors cursor-pointer ${
              statusFilter === status
                ? 'bg-light-primary text-white'
                : 'bg-light-surface text-slate-600 border border-slate-200 hover:bg-secondary-blue/50'
            }`}
          >
            {status === 'all'
              ? 'All Modules'
              : status === 'not_started'
                ? 'Not Started'
                : status === 'in_progress'
                  ? 'In Progress'
                  : 'Completed'}
          </button>
        ))}
      </div>

      {actionError && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl text-rose-700 text-xs font-medium">
          {actionError}
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center bg-light-surface rounded-2xl border border-slate-200/80 card-shadow">
          <div className="inline-block w-8 h-8 border-4 border-light-primary border-t-transparent rounded-full animate-spin mb-3" />
          <p className="text-sm font-semibold text-slate-600">
            Loading learning catalog and saved progress...
          </p>
        </div>
      ) : error ? (
        <div className="p-6 bg-rose-50 border border-rose-200 rounded-2xl text-rose-700 text-sm space-y-3">
          <div>
            <h4 className="font-bold mb-1">Unable to Load Learning Progress</h4>
            <p>{error}</p>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-xl text-xs font-bold cursor-pointer"
          >
            Retry
          </button>
        </div>
      ) : filteredLessons.length === 0 ? (
        <div className="p-8 text-center bg-light-surface rounded-2xl border border-slate-200/80 card-shadow space-y-2">
          <p className="text-sm font-semibold text-slate-600">
            {contentCatalog.length === 0
              ? 'No learning content available from the backend catalog.'
              : 'No modules match the selected progress filter.'}
          </p>
          {statusFilter !== 'all' && (
            <button
              type="button"
              onClick={() => setStatusFilter('all')}
              className="px-4 py-2 bg-light-primary hover:bg-blue-900 text-white rounded-xl text-xs font-bold cursor-pointer"
            >
              Show All Modules
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {filteredLessons.map(({ content, progress, status, progressPercent }) => {
            const isBusy = busyContentId === content.content_id;
            const isExpanded = expandedContentId === content.content_id;
            const badgeStyle =
              status === 'completed'
                ? 'text-status-green bg-emerald-50 border-emerald-200'
                : status === 'in_progress'
                  ? 'text-light-primary bg-secondary-blue border-blue-200'
                  : 'text-slate-600 bg-slate-100 border-slate-200';
            const barColor =
              status === 'completed'
                ? 'bg-status-green'
                : status === 'in_progress'
                  ? 'bg-light-primary'
                  : 'bg-slate-300';

            return (
              <div
                key={content.content_id}
                data-testid={`lesson-card-${content.content_id}`}
                className="bg-light-surface p-5 rounded-2xl border border-slate-200/80 card-shadow space-y-3 flex flex-col justify-between"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-light-primary bg-secondary-blue px-2.5 py-1 rounded-lg">
                      {content.topic_name}
                    </span>
                    <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full border ${badgeStyle}`}>
                      {status.replace('_', ' ')} • {progressPercent}%
                    </span>
                  </div>

                  <div>
                    <h3 className="font-bold font-heading text-slate-800 text-base">
                      {content.title}
                    </h3>
                    <p className="text-xs text-slate-500 mt-1">
                      {content.content_type} • {content.difficulty} • {content.estimated_minutes} min
                    </p>
                  </div>

                  <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${barColor}`}
                      style={{ width: `${progressPercent}%` }}
                    />
                  </div>

                  {isExpanded && (
                    <div className="p-3 bg-warm-cream/60 rounded-xl text-xs text-slate-600 space-y-1 border border-slate-200/60">
                      <p>{content.description}</p>
                      <p className="text-[11px] text-slate-500">
                        Objective: {content.learning_objective}
                      </p>
                      {progress?.completed_at && (
                        <p className="text-[11px] text-status-green font-semibold">
                          Completed at: {new Date(progress.completed_at).toLocaleString()}
                        </p>
                      )}
                    </div>
                  )}
                </div>

                <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <button
                      type="button"
                      onClick={() => {
                        setFocusedId(content.content_id);
                        void onViewLesson(content.content_id);
                      }}
                      className="text-xs font-bold text-light-primary hover:underline cursor-pointer"
                    >
                      Open Lesson
                    </button>
                    <button
                      type="button"
                      onClick={() => handleToggleDetails(content.content_id)}
                      className="text-xs font-semibold text-slate-600 hover:text-light-primary cursor-pointer"
                    >
                      {isExpanded ? 'Hide Details' : 'View Details'}
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {status === 'not_started' && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void onStartLesson(content.content_id)}
                        className="px-3 py-1.5 bg-light-primary hover:bg-blue-900 disabled:opacity-50 text-white rounded-lg text-xs font-bold cursor-pointer"
                      >
                        Start Lesson
                      </button>
                    )}

                    {status !== 'completed' && (
                      <>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() =>
                            void onUpdateProgress(
                              content.content_id,
                              Math.min(100, progressPercent + 25)
                            )
                          }
                          className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 disabled:opacity-50 text-slate-700 rounded-lg text-xs font-bold cursor-pointer"
                        >
                          +25% Progress
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void onCompleteLesson(content.content_id)}
                          className="px-3 py-1.5 bg-status-green hover:bg-emerald-800 disabled:opacity-50 text-white rounded-lg text-xs font-bold cursor-pointer"
                        >
                          Complete Lesson
                        </button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
        </>
      )}
    </div>
  );
};

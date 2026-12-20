import { useState, useEffect, useCallback, useRef } from 'react';
import { Sidebar, type NavTab } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { PerformanceDashboard } from './components/PerformanceDashboard';
import { RecommendationsView } from './components/RecommendationsView';
import { VerifyClaimView } from './components/VerifyClaimView';
import { MyLearningView } from './components/MyLearningView';
import { SettingsView } from './components/SettingsView';
import { HomeView } from './components/HomeView';
import { AssistantView } from './components/AssistantView';
import { FloatingAssistant } from './components/FloatingAssistant';
import { LoginView } from './components/LoginView';
import { AdminStudentsView } from './components/AdminStudentsView';
import { AuthProvider, useAuth } from './context/AuthContext';

import type {
  AssessmentRecordV1,
  AssessmentSubmitRequestV1,
  ContentItemV1,
  EngagementEventItemV1,
  LearningProgressItemV1,
  MasteryResponse,
  RankedResource,
  RankingResponse,
  StudentStreakResponseV1,
  StudentSummaryV1,
  TutorIntent,
  TutorMessageItemV1,
} from './types/api';
import {
  clearTutorMessages,
  fetchEngagementEvents,
  fetchLearningContent,
  fetchRankings,
  fetchStudentAssessments,
  fetchStudentMastery,
  fetchStudentProgress,
  fetchStudentStreak,
  fetchStudents,
  fetchTutorMessages,
  patchStudentProgress,
  pingBackendHealth,
  postEngagementEvent,
  putStudentProgress,
  sendTutorMessage,
  submitStudentAssessment,
} from './services/api';
import { DEMO_SCENARIOS } from './services/demoConfig';

function AuthenticatedWorkspace() {
  const { user, authLoading, sessionNotice, login, logout } = useAuth();

  const [activeTab, setActiveTab] = useState<NavTab>('performance');
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [isConnected, setIsConnected] = useState<boolean | null>(null);

  // Admin student directory & inspected student state
  const [studentsList, setStudentsList] = useState<StudentSummaryV1[]>([]);
  const [studentsTotal, setStudentsTotal] = useState<number>(0);
  const [loadingStudents, setLoadingStudents] = useState<boolean>(false);
  const [studentsError, setStudentsError] = useState<string | null>(null);
  const [adminInspectedStudentId, setAdminInspectedStudentId] = useState<string>('');
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>(DEMO_SCENARIOS[0].id);

  // Mastery State
  const [masteryData, setMasteryData] = useState<MasteryResponse | null>(null);
  const [masteryError, setMasteryError] = useState<string | null>(null);
  const masteryRequestIdRef = useRef<number>(0);

  // Ranking State
  const [rankingData, setRankingData] = useState<RankingResponse | null>(null);
  const [loadingRankings, setLoadingRankings] = useState<boolean>(false);
  const [rankingError, setRankingError] = useState<string | null>(null);
  const rankingRequestIdRef = useRef<number>(0);

  // Persistent Learning Progress & Catalog State
  const [contentCatalog, setContentCatalog] = useState<ContentItemV1[]>([]);
  const [progressItems, setProgressItems] = useState<LearningProgressItemV1[]>([]);
  const [loadingLearning, setLoadingLearning] = useState<boolean>(false);
  const [learningError, setLearningError] = useState<string | null>(null);
  const [learningActionError, setLearningActionError] = useState<string | null>(null);
  const [busyContentId, setBusyContentId] = useState<string | null>(null);
  const learningRequestIdRef = useRef<number>(0);

  // Engagement Events State
  const [engagementEvents, setEngagementEvents] = useState<EngagementEventItemV1[]>([]);
  const [loadingEvents, setLoadingEvents] = useState<boolean>(false);
  const [eventsError, setEventsError] = useState<string | null>(null);
  const eventsRequestIdRef = useRef<number>(0);

  // Assessment State
  const [assessments, setAssessments] = useState<AssessmentRecordV1[]>([]);
  const [submittingAssessment, setSubmittingAssessment] = useState<boolean>(false);
  const [latestAssessmentResult, setLatestAssessmentResult] = useState<AssessmentRecordV1 | null>(
    null
  );
  const [assessmentError, setAssessmentError] = useState<string | null>(null);
  const [assessmentRefreshNote, setAssessmentRefreshNote] = useState<string | null>(null);
  const assessmentsRequestIdRef = useRef<number>(0);

  // Milestone 1: Lesson Reader & Topic Quiz Linking State
  const [focusedLessonId, setFocusedLessonId] = useState<string | null>(null);
  const [quizTopicPrefill, setQuizTopicPrefill] = useState<string | null>(null);
  const [quizContentPrefill, setQuizContentPrefill] = useState<string | null>(null);

  // AI Assistant State
  const [tutorMessages, setTutorMessages] = useState<TutorMessageItemV1[]>([]);
  const [loadingTutorHistory, setLoadingTutorHistory] = useState<boolean>(false);
  const [sendingTutorMessage, setSendingTutorMessage] = useState<boolean>(false);
  const [tutorError, setTutorError] = useState<string | null>(null);
  const [assistantOpen, setAssistantOpen] = useState<boolean>(false);
  const tutorRequestIdRef = useRef<number>(0);

  // Learning Streak State
  const [streakData, setStreakData] = useState<StudentStreakResponseV1 | null>(null);
  const [loadingStreak, setLoadingStreak] = useState<boolean>(false);
  const [streakError, setStreakError] = useState<string | null>(null);
  const streakRequestIdRef = useRef<number>(0);

  // Reset tab & admin inspection state when authenticated user changes
  useEffect(() => {
    if (!user) {
      setStudentsList([]);
      setStudentsTotal(0);
      setAdminInspectedStudentId('');
      setMasteryData(null);
      setRankingData(null);
      setProgressItems([]);
      setEngagementEvents([]);
      setAssessments([]);
      setLatestAssessmentResult(null);
      setAssessmentError(null);
      setAssessmentRefreshNote(null);
      setTutorMessages([]);
      setTutorError(null);
      setStreakData(null);
      setStreakError(null);
      setAssistantOpen(false);
      return;
    }
    if (user.role === 'admin') {
      setActiveTab('students');
    } else {
      setActiveTab('performance');
    }
  }, [user]);

  // Effective student ID: strictly bound to user.student_id for students; admin-inspected for admins
  const activeStudentId =
    user?.role === 'student'
      ? user.student_id || ''
      : user?.role === 'admin'
        ? adminInspectedStudentId
        : '';

  const loadStudentsDirectory = useCallback(async () => {
    if (user?.role !== 'admin') return;
    setLoadingStudents(true);
    setStudentsError(null);
    try {
      const res = await fetchStudents({ limit: 50, offset: 0 });
      setStudentsList(res.students);
      setStudentsTotal(res.total);
    } catch (err: unknown) {
      setStudentsList([]);
      setStudentsError(
        err instanceof Error ? err.message : 'Unable to load student directory.'
      );
    } finally {
      setLoadingStudents(false);
    }
  }, [user?.role]);

  const loadStudentMastery = useCallback(async (id: string) => {
    if (!id) {
      setMasteryData(null);
      return;
    }
    const requestId = ++masteryRequestIdRef.current;
    setMasteryError(null);
    try {
      const data = await fetchStudentMastery(id);
      if (requestId === masteryRequestIdRef.current) {
        setMasteryData(data);
      }
    } catch (err: unknown) {
      if (requestId === masteryRequestIdRef.current) {
        setMasteryData(null);
        setMasteryError(
          err instanceof Error ? err.message : 'Unable to load student mastery from backend.'
        );
      }
    }
  }, []);

  const loadRankings = useCallback(async (id: string, scenarioId: string) => {
    if (!id) {
      setRankingData(null);
      return;
    }
    const requestId = ++rankingRequestIdRef.current;
    setLoadingRankings(true);
    setRankingError(null);
    setRankingData(null);
    try {
      const scenario = DEMO_SCENARIOS.find((sc) => sc.id === scenarioId);
      if (!scenario) {
        if (requestId === rankingRequestIdRef.current) {
          setRankingData(null);
          setRankingError(`Evaluation scenario "${scenarioId}" was not found.`);
        }
        return;
      }
      const data = await fetchRankings({
        ...scenario.request,
        student_id: id,
      });
      if (requestId === rankingRequestIdRef.current) {
        setRankingData(data);
      }
    } catch (err: unknown) {
      if (requestId === rankingRequestIdRef.current) {
        setRankingData(null);
        setRankingError(
          err instanceof Error ? err.message : 'Unable to connect to live recommendation engine.'
        );
      }
    } finally {
      if (requestId === rankingRequestIdRef.current) {
        setLoadingRankings(false);
      }
    }
  }, []);

  const loadLearningProgress = useCallback(async (id: string) => {
    if (!id) {
      setProgressItems([]);
      return;
    }
    const requestId = ++learningRequestIdRef.current;
    setLoadingLearning(true);
    setLearningError(null);
    try {
      const [catalogRes, progressRes] = await Promise.all([
        fetchLearningContent({ limit: 50, offset: 0 }),
        fetchStudentProgress(id, { limit: 100, offset: 0 }),
      ]);
      if (requestId === learningRequestIdRef.current) {
        setContentCatalog(catalogRes.items);
        setProgressItems(progressRes.items);
      }
    } catch (err: unknown) {
      if (requestId === learningRequestIdRef.current) {
        setProgressItems([]);
        setLearningError(
          err instanceof Error ? err.message : 'Unable to load persistent learning progress.'
        );
      }
    } finally {
      if (requestId === learningRequestIdRef.current) {
        setLoadingLearning(false);
      }
    }
  }, []);

  const loadEngagementEvents = useCallback(async (id: string) => {
    if (!id) {
      setEngagementEvents([]);
      return;
    }
    const requestId = ++eventsRequestIdRef.current;
    setLoadingEvents(true);
    setEventsError(null);
    try {
      const res = await fetchEngagementEvents(id, { limit: 10, offset: 0 });
      if (requestId === eventsRequestIdRef.current) {
        setEngagementEvents(res.events);
      }
    } catch (err: unknown) {
      if (requestId === eventsRequestIdRef.current) {
        setEngagementEvents([]);
        setEventsError(
          err instanceof Error ? err.message : 'Unable to load student activity events.'
        );
      }
    } finally {
      if (requestId === eventsRequestIdRef.current) {
        setLoadingEvents(false);
      }
    }
  }, []);

  const loadAssessments = useCallback(async (id: string) => {
    if (!id) {
      setAssessments([]);
      return;
    }
    const requestId = ++assessmentsRequestIdRef.current;
    try {
      const res = await fetchStudentAssessments(id, { limit: 20, offset: 0 });
      if (requestId === assessmentsRequestIdRef.current) {
        setAssessments(res.assessments);
      }
    } catch {
      if (requestId === assessmentsRequestIdRef.current) {
        setAssessments([]);
      }
    }
  }, []);

  const loadStudentStreak = useCallback(async (id: string) => {
    if (!id) {
      setStreakData(null);
      return;
    }
    const requestId = ++streakRequestIdRef.current;
    setLoadingStreak(true);
    setStreakError(null);
    try {
      const res = await fetchStudentStreak(id);
      if (requestId === streakRequestIdRef.current) {
        setStreakData(res);
      }
    } catch (err: unknown) {
      if (requestId === streakRequestIdRef.current) {
        setStreakData(null);
        setStreakError(err instanceof Error ? err.message : 'Unable to load learning streak.');
      }
    } finally {
      if (requestId === streakRequestIdRef.current) {
        setLoadingStreak(false);
      }
    }
  }, []);

  const loadTutorHistory = useCallback(async (id: string) => {
    if (!id) {
      setTutorMessages([]);
      return;
    }
    const requestId = ++tutorRequestIdRef.current;
    setLoadingTutorHistory(true);
    setTutorError(null);
    try {
      const res = await fetchTutorMessages(id, { limit: 50, offset: 0 });
      if (requestId === tutorRequestIdRef.current) {
        setTutorMessages(res.messages);
      }
    } catch (err: unknown) {
      if (requestId === tutorRequestIdRef.current) {
        setTutorMessages([]);
        setTutorError(
          err instanceof Error ? err.message : 'Unable to load AI Assistant conversation.'
        );
      }
    } finally {
      if (requestId === tutorRequestIdRef.current) {
        setLoadingTutorHistory(false);
      }
    }
  }, []);

  // Backend health ping
  useEffect(() => {
    let active = true;
    pingBackendHealth()
      .then(() => {
        if (active) setIsConnected(true);
      })
      .catch(() => {
        if (active) setIsConnected(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Admin-only directory fetch
  useEffect(() => {
    if (user?.role === 'admin') {
      loadStudentsDirectory().catch(() => { });
    }
  }, [user?.role, loadStudentsDirectory]);

  // Sync student-scoped data when authenticated student or admin-inspected student changes
  useEffect(() => {
    if (!user || !activeStudentId) return;
    setLatestAssessmentResult(null);
    setAssessmentError(null);
    setAssessmentRefreshNote(null);
    loadStudentMastery(activeStudentId).catch(() => { });
    loadLearningProgress(activeStudentId).catch(() => { });
    loadEngagementEvents(activeStudentId).catch(() => { });
    loadAssessments(activeStudentId).catch(() => { });
    loadStudentStreak(activeStudentId).catch(() => { });
    loadTutorHistory(activeStudentId).catch(() => { });
  }, [
    user,
    activeStudentId,
    loadStudentMastery,
    loadLearningProgress,
    loadEngagementEvents,
    loadAssessments,
    loadStudentStreak,
    loadTutorHistory,
  ]);

  useEffect(() => {
    if (!user || !activeStudentId) return;
    loadRankings(activeStudentId, selectedScenarioId).catch(() => { });
  }, [user, activeStudentId, selectedScenarioId, loadRankings]);

  // Mutation handlers using activeStudentId
  const handleViewLesson = useCallback(
    async (contentId: string) => {
      if (!activeStudentId) return;
      try {
        await postEngagementEvent(activeStudentId, {
          event_type: 'content_viewed',
          content_id: contentId,
        });
        await loadEngagementEvents(activeStudentId);
      } catch (err: unknown) {
        setLearningActionError(
          err instanceof Error ? err.message : 'Failed to record content view.'
        );
      }
    },
    [activeStudentId, loadEngagementEvents]
  );

  const handleStartLesson = useCallback(
    async (contentId: string) => {
      if (!activeStudentId || busyContentId === contentId) return;
      setFocusedLessonId(contentId);
      const existing = progressItems.find((p) => p.content_id === contentId);
      if (existing?.status === 'completed') {
        return;
      }
      setBusyContentId(contentId);
      setLearningActionError(null);
      try {
        const pct = existing && existing.progress_percent > 0 ? existing.progress_percent : 10;
        await putStudentProgress(activeStudentId, contentId, {
          status: 'in_progress',
          progress_percent: pct,
          time_spent_minutes: existing?.time_spent_minutes ?? 0,
        });
        await postEngagementEvent(activeStudentId, {
          event_type: 'content_started',
          content_id: contentId,
        });
        await Promise.all([
          loadLearningProgress(activeStudentId),
          loadEngagementEvents(activeStudentId),
          loadStudentStreak(activeStudentId),
        ]);
      } catch (err: unknown) {
        setLearningActionError(err instanceof Error ? err.message : 'Failed to start lesson.');
      } finally {
        setBusyContentId(null);
      }
    },
    [activeStudentId, busyContentId, progressItems, loadLearningProgress, loadEngagementEvents]
  );

  const handleUpdateProgress = useCallback(
    async (contentId: string, progressPercent: number) => {
      if (!activeStudentId) return;
      setBusyContentId(contentId);
      setLearningActionError(null);
      const clamped = Math.max(0, Math.min(100, progressPercent));
      const nextStatus =
        clamped >= 100 ? 'completed' : clamped > 0 ? 'in_progress' : 'not_started';
      try {
        const existing = progressItems.find((p) => p.content_id === contentId);
        if (existing) {
          await patchStudentProgress(activeStudentId, contentId, {
            status: nextStatus,
            progress_percent: clamped,
          });
        } else {
          await putStudentProgress(activeStudentId, contentId, {
            status: nextStatus,
            progress_percent: clamped,
            time_spent_minutes: 0,
          });
        }
        if (nextStatus === 'completed') {
          await postEngagementEvent(activeStudentId, {
            event_type: 'content_completed',
            content_id: contentId,
          });
        }
        await Promise.all([
          loadLearningProgress(activeStudentId),
          loadEngagementEvents(activeStudentId),
          loadStudentStreak(activeStudentId),
        ]);
      } catch (err: unknown) {
        setLearningActionError(
          err instanceof Error ? err.message : 'Failed to update lesson progress.'
        );
      } finally {
        setBusyContentId(null);
      }
    },
    [activeStudentId, busyContentId, progressItems, loadLearningProgress, loadEngagementEvents]
  );

  const handleCompleteLesson = useCallback(
    async (contentId: string) => {
      if (!activeStudentId) return;
      const existing = progressItems.find((p) => p.content_id === contentId);
      if (existing?.status === 'completed') {
        return;
      }
      setBusyContentId(contentId);
      setLearningActionError(null);
      try {
        await putStudentProgress(activeStudentId, contentId, {
          status: 'completed',
          progress_percent: 100,
          time_spent_minutes: existing?.time_spent_minutes ?? 0,
        });
        await postEngagementEvent(activeStudentId, {
          event_type: 'content_completed',
          content_id: contentId,
        });
        await Promise.all([
          loadLearningProgress(activeStudentId),
          loadEngagementEvents(activeStudentId),
          loadStudentStreak(activeStudentId),
        ]);
      } catch (err: unknown) {
        setLearningActionError(err instanceof Error ? err.message : 'Failed to complete lesson.');
      } finally {
        setBusyContentId(null);
      }
    },
    [activeStudentId, busyContentId, progressItems, loadLearningProgress, loadEngagementEvents]
  );

  const handleStartRecommendation = useCallback(
    async (resource: RankedResource) => {
      if (!activeStudentId) return;
      setLearningActionError(null);
      try {
        await postEngagementEvent(activeStudentId, {
          event_type: 'recommendation_clicked',
          content_id: resource.content_id,
          metadata: {
            rank: resource.rank,
            integration_status: resource.integration_status,
            source: 'recommendations_view',
          },
        });
        await handleStartLesson(resource.content_id);
        setFocusedLessonId(resource.content_id);
        setActiveTab('learning');
      } catch (err: unknown) {
        setLearningActionError(
          err instanceof Error ? err.message : 'Failed to open recommendation.'
        );
      }
    },
    [activeStudentId, handleStartLesson]
  );

  const handleSubmitAssessment = useCallback(
    async (payload: AssessmentSubmitRequestV1) => {
      if (!activeStudentId) return;
      setSubmittingAssessment(true);
      setAssessmentError(null);
      try {
        const record = await submitStudentAssessment(activeStudentId, payload);
        setLatestAssessmentResult(record);
        const prevMastery = record.previous_mastery_score ?? record.updated_mastery_score;
        setAssessmentRefreshNote(
          `Recommendations updated after ${record.topic_name || record.topic_id} assessment (${Math.round(
            prevMastery
          )}% → ${Math.round(record.updated_mastery_score)}%).`
        );
        await Promise.all([
          loadStudentMastery(activeStudentId),
          loadAssessments(activeStudentId),
          loadEngagementEvents(activeStudentId),
          loadRankings(activeStudentId, selectedScenarioId),
          loadLearningProgress(activeStudentId),
          loadStudentStreak(activeStudentId),
        ]);
      } catch (err: unknown) {
        setAssessmentError(
          err instanceof Error ? err.message : 'Failed to submit assessment.'
        );
      } finally {
        setSubmittingAssessment(false);
      }
    },
    [
      activeStudentId,
      selectedScenarioId,
      loadStudentMastery,
      loadAssessments,
      loadEngagementEvents,
      loadRankings,
      loadLearningProgress,
    ]
  );

  const handleSendTutorMessage = useCallback(
    async (payload: { message: string; topic_id?: string | null; intent?: TutorIntent }) => {
      if (!activeStudentId) return;
      setSendingTutorMessage(true);
      setTutorError(null);
      try {
        const res = await sendTutorMessage(activeStudentId, payload);
        setTutorMessages((prev) => [...prev, res.student_message, res.tutor_message]);
      } catch (err: unknown) {
        setTutorError(
          err instanceof Error ? err.message : 'Unable to send message to AI Assistant.'
        );
      } finally {
        setSendingTutorMessage(false);
      }
    },
    [activeStudentId]
  );

  const handleClearTutorConversation = useCallback(async () => {
    if (!activeStudentId) return;
    setTutorError(null);
    try {
      await clearTutorMessages(activeStudentId);
      setTutorMessages([]);
    } catch (err: unknown) {
      setTutorError(
        err instanceof Error ? err.message : 'Unable to clear conversation history.'
      );
    }
  }, [activeStudentId]);

  if (authLoading) {
    return (
      <div className="min-h-screen bg-warm-cream flex items-center justify-center p-6">
        <div className="bg-white rounded-2xl border border-[#e8edf5] card-shadow p-8 text-center space-y-3">
          <div className="inline-block w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
          <p className="text-sm font-semibold text-slate-600">Restoring session...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <LoginView onLogin={login} sessionNotice={sessionNotice} />;
  }

  const availableStudents = studentsList.map((st) => ({ id: st.student_id, name: st.name }));
  const inspectedStudentRecord = studentsList.find((st) => st.student_id === activeStudentId);

  const displayName =
    user.role === 'admin' && !activeStudentId
      ? user.username
      : masteryData?.student_name || inspectedStudentRecord?.name || user.username;

  const overallScore = Math.round(
    masteryData?.topic_mastery && masteryData.topic_mastery.length > 0
      ? masteryData.topic_mastery.reduce((acc, t) => acc + t.assessment_score, 0) /
      masteryData.topic_mastery.length
      : inspectedStudentRecord?.overall_score ?? 0
  );

  const needsAdminSelection = user.role === 'admin' && !activeStudentId;

  const renderAdminSelectPrompt = (title: string) => (
    <div className="p-6">
      <div className="bg-white rounded-2xl border border-slate-200/80 card-shadow p-8 text-center space-y-3 max-w-xl mx-auto">
        <h3 className="text-lg font-bold text-slate-800">{title}</h3>
        <p className="text-sm text-slate-500">
          You are signed in as an administrator ({user.username}). Select a student from the Student
          Directory to inspect their mastery, learning progress, or recommendations.
        </p>
        <button
          type="button"
          onClick={() => setActiveTab('students')}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold cursor-pointer"
        >
          Open Student Directory
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen antialiased flex flex-col md:flex-row text-slate-700 bg-warm-cream">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        userRole={user.role}
        studentName={displayName}
        studentMeta={activeStudentId ? `${activeStudentId} • ${user.role}` : user.role}
        overallScore={activeStudentId ? overallScore : undefined}
      />

      <main className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        <TopBar
          searchTerm={searchTerm}
          onSearchChange={setSearchTerm}
          isConnected={isConnected}
          studentId={activeStudentId}
          studentName={displayName}
          userRole={user.role}
          availableStudents={user.role === 'admin' ? availableStudents : undefined}
          onSelectStudent={user.role === 'admin' ? (id) => setAdminInspectedStudentId(id) : undefined}
          onLogout={() => void logout()}
        />

        {activeTab === 'students' && user.role === 'admin' && (
          <AdminStudentsView
            students={studentsList}
            total={studentsTotal}
            loading={loadingStudents}
            error={studentsError}
            selectedStudentId={activeStudentId || null}
            onRetry={() => void loadStudentsDirectory()}
            onInspectStudent={(sid) => {
              setAdminInspectedStudentId(sid);
              setActiveTab('performance');
            }}
          />
        )}

        {activeTab === 'performance' &&
          (needsAdminSelection ? (
            renderAdminSelectPrompt('No Student Selected for Inspection')
          ) : (
            <PerformanceDashboard
              studentId={activeStudentId}
              studentNameFallback={displayName}
              masteryData={masteryData}
              masteryError={masteryError}
              onRetryMastery={() => void loadStudentMastery(activeStudentId)}
              overallScore={overallScore}
              searchTerm={searchTerm}
              progressItems={progressItems}
              assessments={assessments}
              engagementEvents={engagementEvents}
              loadingEvents={loadingEvents}
              eventsError={eventsError}
              onRetryEvents={() => void loadEngagementEvents(activeStudentId)}
              streakData={streakData}
              streakLoading={loadingStreak}
              streakError={streakError}
              onRetryStreak={() => void loadStudentStreak(activeStudentId)}
              onNavigateTab={setActiveTab}
            />
          ))}

        {activeTab === 'recommendations' &&
          (needsAdminSelection ? (
            renderAdminSelectPrompt('Select a Student to Inspect Recommendations')
          ) : (
            <RecommendationsView
              studentId={activeStudentId}
              rankingData={rankingData}
              loading={loadingRankings}
              error={rankingError}
              onRefresh={() => loadRankings(activeStudentId, selectedScenarioId)}
              selectedScenarioId={selectedScenarioId}
              onSelectScenario={setSelectedScenarioId}
              scenarios={DEMO_SCENARIOS.map((sc) => ({ id: sc.id, name: sc.name }))}
              onStartLearning={handleStartRecommendation}
              onViewContent={handleViewLesson}
              assessmentRefreshNote={assessmentRefreshNote}
            />
          ))}

        {activeTab === 'verify' && <VerifyClaimView />}

        {activeTab === 'assistant' &&
          (needsAdminSelection ? (
            renderAdminSelectPrompt('Select a Student to Inspect AI Assistant')
          ) : (
            <AssistantView
              studentId={activeStudentId}
              studentName={displayName}
              topics={masteryData?.topic_mastery || []}
              messages={tutorMessages}
              loadingHistory={loadingTutorHistory}
              sending={sendingTutorMessage}
              error={tutorError}
              onRetryHistory={() => void loadTutorHistory(activeStudentId)}
              onSendMessage={handleSendTutorMessage}
              onClearConversation={handleClearTutorConversation}
            />
          ))}

        {(activeTab === 'learning' || activeTab === 'assessments') &&
          (needsAdminSelection ? (
            renderAdminSelectPrompt('Select a Student to Inspect Learning Progress')
          ) : (
            <MyLearningView
              studentId={activeStudentId}
              contentCatalog={contentCatalog}
              progressItems={progressItems}
              loading={loadingLearning}
              error={learningError}
              actionError={learningActionError}
              busyContentId={busyContentId}
              onRetry={() => void loadLearningProgress(activeStudentId)}
              onViewLesson={handleViewLesson}
              onStartLesson={handleStartLesson}
              onUpdateProgress={handleUpdateProgress}
              onCompleteLesson={handleCompleteLesson}
              topicsList={masteryData?.topic_mastery || []}
              assessments={assessments}
              submittingAssessment={submittingAssessment}
              assessmentResult={latestAssessmentResult}
              assessmentError={assessmentError}
              onSubmitAssessment={handleSubmitAssessment}
              mode={activeTab === 'assessments' ? 'assessments' : 'all'}
              focusedContentId={focusedLessonId}
              onFocusContent={setFocusedLessonId}
              preselectedTopicId={quizTopicPrefill}
              preselectedContentId={quizContentPrefill}
              onTakeTopicAssessment={(topicId, contentId) => {
                setQuizTopicPrefill(topicId);
                setQuizContentPrefill(contentId);
                setActiveTab('assessments');
              }}
            />
          ))}

        {activeTab === 'settings' && (
          <SettingsView
            studentId={activeStudentId}
            studentName={displayName}
            userRole={user.role}
            username={user.username}
            email={user.email}
            overallScore={overallScore}
            onSelectStudent={user.role === 'admin' ? (id) => setAdminInspectedStudentId(id) : undefined}
            availableStudents={user.role === 'admin' ? availableStudents : undefined}
            onLogout={() => void logout()}
          />
        )}

        {activeTab === 'home' &&
          (needsAdminSelection ? (
            renderAdminSelectPrompt('Select a Student to View Overview')
          ) : (
            <HomeView
              studentId={activeStudentId}
              studentName={displayName}
              masteryData={masteryData}
              overallScore={overallScore}
              progressItems={progressItems}
              assessments={assessments}
              rankingData={rankingData}
              engagementEvents={engagementEvents}
              streakData={streakData}
              streakLoading={loadingStreak}
              streakError={streakError}
              onRetryStreak={() => void loadStudentStreak(activeStudentId)}
              onNavigateTab={setActiveTab}
            />
          ))}
      </main>

      {(!needsAdminSelection && activeStudentId) && (
        <FloatingAssistant
          open={assistantOpen}
          onToggle={() => setAssistantOpen((prev) => !prev)}
          onClose={() => setAssistantOpen(false)}
          studentId={activeStudentId}
          studentName={displayName}
          topics={masteryData?.topic_mastery || []}
          messages={tutorMessages}
          loadingHistory={loadingTutorHistory}
          sending={sendingTutorMessage}
          error={tutorError}
          onRetryHistory={() => void loadTutorHistory(activeStudentId)}
          onSendMessage={handleSendTutorMessage}
          onClearConversation={handleClearTutorConversation}
        />
      )}
    </div>
  );
}

export function App() {
  return (
    <AuthProvider>
      <AuthenticatedWorkspace />
    </AuthProvider>
  );
}

export default App;

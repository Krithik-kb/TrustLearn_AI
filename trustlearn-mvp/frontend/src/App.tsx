import { useState, useEffect, useCallback } from 'react';
import { Sidebar, type NavTab } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { PerformanceDashboard } from './components/PerformanceDashboard';
import { RecommendationsView } from './components/RecommendationsView';
import { VerifyClaimView } from './components/VerifyClaimView';
import { MyLearningView } from './components/MyLearningView';
import { SettingsView } from './components/SettingsView';
import { HomeView } from './components/HomeView';

import type { MasteryResponse, RankingResponse } from './types/api';
import { fetchStudentMastery, fetchRankings, pingBackendHealth } from './services/api';
import { DEMO_STUDENTS, DEMO_SCENARIOS } from './services/demoConfig';

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('performance');
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [isConnected, setIsConnected] = useState<boolean | null>(null);

  // Student State (default to STU_001)
  const [selectedStudentId, setSelectedStudentId] = useState<string>('STU_001');
  const [masteryData, setMasteryData] = useState<MasteryResponse | null>(null);
  const [rankingData, setRankingData] = useState<RankingResponse | null>(null);

  const [loadingRankings, setLoadingRankings] = useState<boolean>(false);
  const [rankingError, setRankingError] = useState<string | null>(null);

  // Available students list
  const availableStudents = DEMO_STUDENTS.map((st) => ({
    id: st.student_id,
    name: st.name,
  }));

  const activeStudentProfile =
    DEMO_STUDENTS.find((st) => st.student_id === selectedStudentId) || DEMO_STUDENTS[0];

  // 1. Load Student Mastery from PS-4 backend
  const loadStudentMastery = useCallback(async (id: string) => {
    try {
      const data = await fetchStudentMastery(id);
      setMasteryData(data);
    } catch {
      // Graceful fallback to student profile data
      const student = DEMO_STUDENTS.find((s) => s.student_id === id) || DEMO_STUDENTS[0];
      setMasteryData({
        student_id: student.student_id,
        student_name: student.name,
        programming_experience: student.programming_experience,
        learning_preference: student.learning_preference,
        primary_weaknesses: ['TOPIC_011', 'TOPIC_012'],
        developing_topics: ['TOPIC_006', 'TOPIC_010'],
        mastered_topics: ['TOPIC_001', 'TOPIC_002', 'TOPIC_005'],
        topic_mastery: [
          {
            topic_id: 'TOPIC_001',
            topic_name: 'Arrays & Strings',
            assessment_score: 85,
            mastery_level: 'mastery',
            questions_attempted: 20,
            questions_correct: 17,
          },
          {
            topic_id: 'TOPIC_006',
            topic_name: 'Linked Lists',
            assessment_score: 70,
            mastery_level: 'developing',
            questions_attempted: 15,
            questions_correct: 11,
          },
          {
            topic_id: 'TOPIC_010',
            topic_name: 'Trees',
            assessment_score: 65,
            mastery_level: 'developing',
            questions_attempted: 15,
            questions_correct: 10,
          },
          {
            topic_id: 'TOPIC_011',
            topic_name: 'Graphs',
            assessment_score: 58,
            mastery_level: 'weakness',
            questions_attempted: 12,
            questions_correct: 7,
          },
          {
            topic_id: 'TOPIC_012',
            topic_name: 'Dynamic Programming',
            assessment_score: 45,
            mastery_level: 'weakness',
            questions_attempted: 10,
            questions_correct: 4,
          },
          {
            topic_id: 'TOPIC_005',
            topic_name: 'Hashing & Databases',
            assessment_score: 80,
            mastery_level: 'mastery',
            questions_attempted: 16,
            questions_correct: 13,
          },
        ],
      });
    }
  }, []);

  // 3. Load Candidate Recommendations
  const loadRankings = useCallback(async (id: string) => {
    setLoadingRankings(true);
    setRankingError(null);
    try {
      const scenario =
        DEMO_SCENARIOS.find((sc) => sc.student_id === id) || DEMO_SCENARIOS[0];
      const data = await fetchRankings(scenario.request);
      setRankingData(data);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setRankingError(err.message);
      } else {
        setRankingError('Unable to connect to live recommendation engine.');
      }
    } finally {
      setLoadingRankings(false);
    }
  }, []);

  // Initial load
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

  useEffect(() => {
    loadStudentMastery(selectedStudentId).catch(() => {});
    loadRankings(selectedStudentId).catch(() => {});
  }, [selectedStudentId, loadStudentMastery, loadRankings]);

  // Overall score: from student profile or computed from mastery
  const overallScore = Math.round(
    masteryData?.topic_mastery && masteryData.topic_mastery.length > 0
      ? masteryData.topic_mastery.reduce((acc, t) => acc + t.assessment_score, 0) /
          masteryData.topic_mastery.length
      : activeStudentProfile.overall_score || 72
  );

  const studentName = masteryData?.student_name || activeStudentProfile.name;

  return (
    <div className="min-h-screen antialiased flex flex-col md:flex-row text-slate-700 bg-[#f6f8fc]">
      {/* BEGIN: Sidebar Navigation */}
      <Sidebar activeTab={activeTab} onSelectTab={setActiveTab} />

      {/* BEGIN: Main Dashboard Content Area */}
      <main className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        {/* BEGIN: Top Bar Navigation */}
        <TopBar
          searchTerm={searchTerm}
          onSearchChange={setSearchTerm}
          isConnected={isConnected}
          studentId={selectedStudentId}
          studentName={studentName}
          availableStudents={availableStudents}
          onSelectStudent={(id) => setSelectedStudentId(id)}
        />

        {/* Dynamic View rendering based on active tab */}
        {activeTab === 'performance' && (
          <PerformanceDashboard
            masteryData={masteryData}
            overallScore={overallScore}
            onNavigateTab={setActiveTab}
          />
        )}

        {activeTab === 'recommendations' && (
          <RecommendationsView
            rankingData={rankingData}
            loading={loadingRankings}
            error={rankingError}
            onRefresh={() => loadRankings(selectedStudentId)}
          />
        )}

        {activeTab === 'verify' && <VerifyClaimView />}

        {activeTab === 'learning' && <MyLearningView />}

        {activeTab === 'settings' && (
          <SettingsView
            studentId={selectedStudentId}
            studentName={studentName}
            onSelectStudent={(id) => setSelectedStudentId(id)}
            availableStudents={availableStudents}
          />
        )}

        {activeTab === 'home' && <HomeView onNavigateTab={setActiveTab} />}
      </main>
    </div>
  );
}

export default App;
